"""Coordinated movement between two CAD grids for the sequencing example.

All arrays follow model ID order. Positions are 3D sphere centers, Z up.
The trajectories are cubic splines. We optimize their control points jointly
rather than steering bodies frame by frame, so playback is deterministic and
can be sampled at any frame rate. No renderer or CAD kernel is required.
"""

import numpy as np
from scipy.interpolate import BSpline
from scipy.optimize import minimize
from scipy.spatial.distance import pdist


def _basis(count):
    """Uniform cubic interpolation with reflected end controls.

    Reflection keeps zero curvature at the endpoints and interpolates them.
    On [0,1] the resulting basis weights are nonnegative and sum to 1.
    """
    eye = np.eye(count)
    coeff = np.vstack((2 * eye[0] - eye[1], eye, 2 * eye[-1] - eye[-2]))
    return BSpline(np.arange(-3, count + 3) / (count - 1), coeff, 3)


def _clock(t):
    # Integrate a smooth speed envelope, with 1.2 s ramps on a six-second move.
    width = .2
    s = min(t, 1 - t)
    if s < width:
        x = s / width
        u = width * x ** 3 * (1 - .5 * x)
    else:
        u = s - .5 * width
    u /= 1 - width
    return u if t <= .5 else 1 - u


def _choreography(start, finish, count, arc, stagger):
    delta = finish - start
    center = .5 * (start + finish)
    u = np.linspace(0, 1, count)[:, None, None]
    # A diagonal wave, then a shared handedness for all passing arcs.
    phase = .65 * start[:, 0] / 6.24 + .35 * start[:, 1] / 3.76
    offset = stagger * phase[:, None] * delta
    offset[:, 0] += arc * delta[:, 1] + .12 * center[:, 0]
    offset[:, 1] += -arc * delta[:, 0] + .12 * center[:, 1]
    offset[:, 2] = .66 + .32 * np.tanh(.35 * delta[:, 0] - .25 * delta[:, 1])
    return start + u * delta + np.sin(np.pi * u) * offset


def make_paths(start, finish, radii, camera):
    """Return a callable from normalized time to an array of shape (N, 3).

    Plan all flights once. Separation uses the supplied bounding spheres.
    Screen-space proximity along the camera direction is a soft preference.
    """
    start, finish, radii, camera = [np.asarray(x, float) for x in (start, finish, radii, camera)]
    n = len(start)
    count = 17
    basis = _basis(count)
    lower = np.minimum(start, finish)
    upper = np.maximum(start, finish)
    lower[:, :2] = lower[:, :2].min(axis=0) - .74
    upper[:, :2] = upper[:, :2].max(axis=0) + .74
    upper[:, 2] += 1.49
    limits = np.tile(np.stack((lower, upper), axis=2).reshape(-1, 2), (count - 2, 1))
    controls = np.empty((count, n, 3))
    direction = camera / np.linalg.norm(camera)
    projection = np.eye(3) - np.outer(direction, direction)
    first, second = np.triu_indices(n, 1)
    span = radii[first] + radii[second]
    # Quadratic bending, speed, and target penalties are constant across passes.
    velocity = np.diff(np.eye(count), axis=0)
    bend = np.diff(velocity, axis=0)
    regularizer = .45 * velocity.T @ velocity + 3 * bend.T @ bend

    def solve(samples, radius_scale, stiffness, appearance, iterations):
        b = basis(np.linspace(0, 1, samples))
        weight = (count - 1) / (samples - 1)
        required = radius_scale * span + .064
        projected = .90 * span
        broad = np.maximum(required, projected) ** 2

        def objective(x):
            controls[1:-1] = x.reshape(count - 2, n, 3)
            ctrl = controls.reshape(count, -1)
            drift = ctrl - target.reshape(ctrl.shape)
            reg = regularizer @ ctrl
            loss = .05 * np.sum(drift * drift) + np.sum(reg * ctrl)
            grad = reg + .05 * drift
            pos = (b @ ctrl).reshape(samples, n, 3)
            screen = pos @ projection
            # Orthographic projection never increases distance. Its neighbor
            # list therefore covers every potential 3D collision as well.
            d2 = np.empty((samples, len(first)))
            for k in range(samples):
                pdist(screen[k], 'sqeuclidean', out=d2[k])
            t, pair = np.nonzero(d2 < broad)
            a, c = first[pair], second[pair]
            delta = pos[t, a] - pos[t, c]
            length = np.sqrt(np.einsum('ij,ij->i', delta, delta) + 1e-16)
            visible = np.sqrt(d2[t, pair] + 1e-16)
            gap = np.minimum(length - required[pair], 0)
            overlap = np.minimum(visible - projected[pair], 0)
            # Reserve a clear silhouette even when projected bounding spheres
            # overlap slightly. A deep occlusion is much more distracting.
            shadow = np.minimum(visible - .74 * span[pair], 0)
            loss += weight * (stiffness * (gap @ gap)
                             + appearance * (overlap @ overlap + 70 * (shadow @ shadow)))
            force = ((stiffness * gap / length)[:, None] * delta
                     + (appearance * (overlap + 70 * shadow) / visible)[:, None] * (delta @ projection))
            ids = np.concatenate((t * n + a, t * n + c))
            f = np.vstack((force, -force))
            push = np.stack([np.bincount(ids, component, minlength=samples*n)
                             for component in f.T], axis=1)
            grad += weight * b.T @ push.reshape(samples, n * 3)
            return loss * .5, grad[1:-1].ravel()

        result = minimize(objective, controls[1:-1].ravel(), method='L-BFGS-B', jac=True,
                          bounds=limits, options={'maxiter': iterations, 'ftol': 1e-9})
        controls[1:-1] = result.x.reshape(count - 2, n, 3)
        return result.fun

    def check():
        # Certify continuous separation between frames. On each subinterval,
        # replace a pair's relative position by its chord, and find the closest
        # point to the origin analytically. A twice-differentiable path differs
        # from its chord by at most max(|acceleration|) * dt^2 / 8. For a cubic
        # spline acceleration is piecewise linear and peaks at a knot.
        steps = 192
        flat = controls.reshape(count, -1)
        path = (basis(np.linspace(0, 1, steps + 1)) @ flat).reshape(steps + 1, n, 3)
        acceleration = (basis(np.linspace(0, 1, count), nu=2) @ flat).reshape(-1, 3)
        error = 2 * np.linalg.norm(acceleration, axis=1).max() / (8 * steps**2)
        delta = path[:, first] - path[:, second]
        edge = np.diff(delta, axis=0)
        fraction = (-np.sum(delta[:-1] * edge, axis=2)
                    / np.maximum(np.sum(edge**2, axis=2), 1e-30)).clip(0, 1)
        closest = delta[:-1] + fraction[:, :, None] * edge
        gap = np.min(np.linalg.norm(closest, axis=2) - span) - error
        visible = np.min(np.linalg.norm(delta @ projection, axis=2) / span)
        return gap, visible

    # Different passing directions can lead to distinct local minima. Try both
    # handednesses and keep the least costly collision-free choreography.
    best, coeff = np.inf, None
    for attempt, (arc, stagger) in enumerate(((.15, .18), (-.19, -.18), (.22, -.2),
                                               (-.14, .21), (.1, .12), (-.24, -.1))):
        target = _choreography(start, finish, count, arc, stagger).clip(lower, upper)
        controls[:] = target
        controls[0], controls[-1] = start, finish
        solve(33, .88, 12, .5, 80)
        solve(65, 1, 100, 1, 140)
        cost = solve(81, 1, 800, 1, 160)
        gap, visibility = check()
        cost += 1000 * max(0, .55 - visibility)
        if gap > 0 and cost < best:
            best = cost
            coeff = controls.reshape(count, -1).copy()
        if attempt >= 2 and coeff is not None:
            break
    if coeff is None:
        raise RuntimeError('No collision-free motion found. Check grid spacing and sphere radii.')

    def position(t):
        if t <= 0:
            return start.copy()
        if t >= 1:
            return finish.copy()
        return (basis(_clock(float(t))) @ coeff).reshape(n, 3)
    return position
