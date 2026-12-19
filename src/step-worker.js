let reader;
self.onmessage = async ({data}) => {
  try {
    if (!reader) reader = await occtimportjs({wasmBinary: data.wasm});
    const positions = Cad.triangulate(reader, data.buffer);
    self.postMessage({positions}, [positions.buffer]);
  } catch (error) {
    self.postMessage({error:error.message || 'Failed to read STEP geometry.'});
  }
};
