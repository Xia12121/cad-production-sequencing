// A small headless Metal renderer. The host owns the meshes, camera and timing.
// One reusable bottom-level acceleration structure per STEP model.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <vector>
#include <cstring>
#include <cstdio>
#include <cstdint>

static id<MTLDevice> gpu;
static id<MTLCommandQueue> commands;
static id<MTLBuffer> vertices, settings, transforms, firstVertex, output;
static id<MTLAccelerationStructure> top;
static id<MTLBuffer> scratch, instances;
static MTLInstanceAccelerationStructureDescriptor* world;
static NSMutableArray<id<MTLAccelerationStructure>> *shapes;
static id<MTLComputePipelineState> pipeline[3];
static id<MTLTexture> layers[5];
static int modelCount;
static int width,height,rx,ry;

static id<MTLAccelerationStructure> makeStructure(MTLAccelerationStructureDescriptor *d){
    MTLAccelerationStructureSizes sizes=[gpu accelerationStructureSizesWithDescriptor:d];
    auto accel=[gpu newAccelerationStructureWithSize:sizes.accelerationStructureSize];
    auto tmp=[gpu newBufferWithLength:sizes.buildScratchBufferSize options:MTLResourceStorageModePrivate];
    auto job=[commands commandBuffer];
    auto enc=[job accelerationStructureCommandEncoder];
    [enc buildAccelerationStructure:accel descriptor:d scratchBuffer:tmp scratchBufferOffset:0];
    [enc endEncoding];
    [job commit];
    [job waitUntilCompleted];
    if(job.error) NSLog(@"%@",job.error);
    return accel;
}
extern "C" int startRenderer(int w,int h,int upscale,int n,const int *offsets,const float *mesh,const char *source) {
  @autoreleasepool {
    gpu = MTLCreateSystemDefaultDevice();
    if(!gpu || !gpu.supportsRaytracing){fprintf(stderr,"Hardware ray tracing unavailable.\n");return 0;}
    commands=[gpu newCommandQueue];
    width=w;height=h;rx=w*upscale;ry=h*upscale;modelCount=n;
    NSError *err=nil;
    id<MTLLibrary> lib=[gpu newLibraryWithSource:[NSString stringWithUTF8String:source] options:nil error:&err];
    if(!lib){ NSLog(@"%@",err); return 0;}
    NSArray *names=@[@"trace",@"light",@"resolve"];
    for(int i=0;i<3;i++){
        pipeline[i]=[gpu newComputePipelineStateWithFunction:[lib newFunctionWithName:names[i]] error:&err];
        if(!pipeline[i]){NSLog(@"%@",err);return 0;}
    }
    vertices=[gpu newBufferWithBytes:mesh length:(size_t)offsets[n]*24 options:MTLResourceStorageModeShared];
    firstVertex=[gpu newBufferWithBytes:offsets length:n*4 options:MTLResourceStorageModeShared];
    output=[gpu newBufferWithLength:w*h*4 options:MTLResourceStorageModeShared];
    settings=[gpu newBufferWithLength:512 options:MTLResourceStorageModeShared];
    transforms=[gpu newBufferWithLength:n*80 options:MTLResourceStorageModeShared];
    instances=[gpu newBufferWithLength:n*sizeof(MTLAccelerationStructureInstanceDescriptor) options:MTLResourceStorageModeShared];
    shapes=[NSMutableArray array];
    for(int i=0;i<n;i++){
        auto geo=[MTLAccelerationStructureTriangleGeometryDescriptor descriptor];
        geo.vertexBuffer=vertices;
        geo.vertexStride=24;
        geo.vertexBufferOffset=offsets[i]*24;
        geo.triangleCount=(offsets[i+1]-offsets[i])/3;
        geo.opaque=YES;
        auto desc=[MTLPrimitiveAccelerationStructureDescriptor descriptor];
        desc.geometryDescriptors=@[geo];
        [shapes addObject:makeStructure(desc)];
    }
    world=[MTLInstanceAccelerationStructureDescriptor descriptor];
    world.instancedAccelerationStructures=shapes;
    world.instanceCount=n;
    world.instanceDescriptorBuffer=instances;
    auto sizes=[gpu accelerationStructureSizesWithDescriptor:world];
    top=[gpu newAccelerationStructureWithSize:sizes.accelerationStructureSize];
    scratch=[gpu newBufferWithLength:sizes.buildScratchBufferSize options:MTLResourceStorageModePrivate];
    for(int i=0;i<5;i++){
      auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:rx height:ry mipmapped:NO];
      d.storageMode=MTLStorageModePrivate;
      d.usage=MTLTextureUsageShaderWrite | MTLTextureUsageShaderRead;
      layers[i]=[gpu newTextureWithDescriptor:d];
    }
    return 1;
  }
}
extern "C" double renderFrame(const float *camera,const float *models, unsigned char* rgba) {
  @autoreleasepool {
    auto refs=(MTLAccelerationStructureInstanceDescriptor*)instances.contents;
    memcpy(settings.contents,camera,4*64);
    memcpy(transforms.contents,models,modelCount*80);
    for(int i=0;i<modelCount;i++){
      auto &ref=refs[i]; const float *m=models+20*i;
      ref.options=MTLAccelerationStructureInstanceOptionOpaque;
      ref.mask=m[19]>0.5?255:0;
      ref.intersectionFunctionTableOffset=0;
      ref.accelerationStructureIndex=i;
      for(int j=0;j<4;j++)for(int k=0;k<3;k++)
          ref.transformationMatrix.columns[j].elements[k]=m[4*j+k];
    }
    auto job=[commands commandBuffer];
    auto accel=[job accelerationStructureCommandEncoder];
    [accel buildAccelerationStructure:top descriptor:world scratchBuffer:scratch scratchBufferOffset:0];
    [accel endEncoding];
    for(int pass=0;pass<3;pass++){
      auto enc=[job computeCommandEncoder];
      [enc setComputePipelineState:pipeline[pass]];
      [enc setBuffer:settings offset:0 atIndex:0];
      if(pass==0){
        [enc setBuffer:transforms offset:0 atIndex:1];
        [enc setBuffer:vertices offset:0 atIndex:2];
        [enc setBuffer:firstVertex offset:0 atIndex:3];
        [enc setAccelerationStructure:top atBufferIndex:4];
        for(id<MTLAccelerationStructure> b in shapes)[enc useResource:b usage:MTLResourceUsageRead];
      }
      if(pass==2)[enc setBuffer:output offset:0 atIndex:5];
      for(int j=0;j<5;j++) [enc setTexture:layers[j] atIndex:j];
      [enc dispatchThreads:MTLSizeMake(pass==2?width:rx,pass==2?height:ry,1)
         threadsPerThreadgroup:MTLSizeMake(16,8,1)];
      [enc endEncoding];
    }
    [job commit];[job waitUntilCompleted];
    if(job.error){NSLog(@"%@",job.error);return -1;}
    memcpy(rgba,output.contents,width*height*4);
    return (job.GPUEndTime-job.GPUStartTime)*1000.0;
  }
}
