"""Temporal-only reference substitution; no encode, playback or policy calls."""
import argparse
from bisect import bisect_right
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import shutil
import zipfile

import numpy as np

from wu_source.acquire import sha256
from wu_pose.core import load_roster, load_selected, project_selected
from wu_pipeline.media import call, probe, timeline, sample_frames
from wu_pipeline.metrics import mse_map, aggregate_native
from wu_pipeline_v2.spec import verify
from wu_pipeline_v2.audit import verify_export, media_record, validate_labels
from wu_pipeline_v2.replay import scalar_labels, compare
from wu_feasibility.spec import EXPORT, canonical, text_hash

PACKAGE = Path(__file__).resolve().parent
CONTROLS = {'e1v03', 'e2v03', 'e2v07', 'e2v08'}


def require(test, message):
    if not test:
        raise ValueError(message)


def save(path, value):
    with path.open('xb') as f:
        f.write(canonical(value) + b'\n')


def indices(pts, tb, seconds=60):
    require(pts and pts[0] == 0 and tb > 0 and
            all(b > a for a, b in zip(pts, pts[1:])), 'Invalid presentation times')
    require(pts[-1]*tb > seconds - Fraction(1, 2), 'Incomplete source')
    def pick(hz, ticks):
        grid = [int(p*tb*hz + Fraction(1, 2)) for p in pts]
        return [bisect_right(grid, k)-1 for k in ticks]
    return pick(1, range(seconds)), pick(30, range(14, 30*seconds, 30))


def gray(source, filters, n):
    raw = call(['ffmpeg', '-nostdin', '-v', 'error', '-t', '60', '-i', source,
                '-map', '0:v:0', '-an', '-vf', filters+',scale=960:480:flags=lanczos,format=gray',
                '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'gray', 'pipe:1'])
    require(len(raw) == n*480*960, 'Invalid sample count')
    return np.frombuffer(raw, dtype=np.uint8).reshape(n, 480, 960)


def references(source, clip):
    meta = json.loads(call(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                            '-read_intervals', '%+61', '-show_entries',
                            'frame=pts:stream=time_base,start_time', '-of', 'json', source]))
    stream, = meta['streams']
    require(Fraction(stream['start_time']) == 0, 'Nonzero time origin')
    tb = Fraction(stream['time_base'])
    pts = [int(f['pts']) for f in meta['frames']]
    a, b = indices(pts, tb)
    union = sorted(set(a+b))
    selected = gray(source, "select='" + '+'.join(f'eq(n,{i})' for i in union) + "'", len(union))
    old = sample_frames(source).astype(np.uint8)
    new = gray(source, 'fps=30,fps=1', 60)
    for pick, expected in [(a, old), (b, new)]:
        require(all(np.array_equal(selected[union.index(i)], frame)
                    for i, frame in zip(pick, expected)), 'PTS/index cross-check failed')
    changed = np.flatnonzero(np.any(old != new, axis=(1, 2))).tolist()
    shifts = [pts[j]-pts[i] for i, j in zip(a, b)]
    phase = clip['phase_diagnostic']['different_sample_bins']
    require(set(changed) <= set(phase) and (not phase) == (clip['clip'] in CONTROLS),
            'Pixel phase diagnostic changed')
    lineage = dict(clip=clip['clip'], time_base=str(tb), source_sha256=clip['source_sha256'],
                   direct_indices=a, aligned_indices=b, direct_pts=[pts[i] for i in a],
                   aligned_pts=[pts[i] for i in b], shift_ticks=shifts,
                   changed_indices=sum(i != j for i, j in zip(a, b)),
                   changed_gray_bins=changed, original_phase_bins=phase,
                   direct_gray_sha256=hashlib.sha256(old).hexdigest(),
                   aligned_gray_sha256=hashlib.sha256(new).hexdigest())
    return old.astype(np.float32), new.astype(np.float32), lineage


def measure_clip(source, renditions, output, clip, archive, records):
    name = clip['clip']
    directory = output / name
    directory.mkdir()
    print(name, 'checking source samples', flush=True)
    primary, aligned, result = references(source, clip)
    with np.load(EXPORT / name / 'sender_maps.npz', allow_pickle=False) as data:
        baseline = data['mse']
    maps = []
    for rung, row in enumerate(clip['media']):
        require(row['rung'] == rung, 'Rung order changed')
        path = renditions / media_record(renditions, row['rendition'], 60)
        timeline(probe(path), 60)
        frames = sample_frames(path)
        require(np.array_equal(mse_map(primary, frames), baseline[rung]), 'Primary map mismatch')
        maps.append(mse_map(aligned, frames))
    maps = np.stack(maps)
    result['changed_tiles'] = int(np.count_nonzero(maps != baseline))
    require(not np.any(np.delete(maps != baseline, result['changed_gray_bins'], axis=1)),
            'Tile changes outside phase differences')
    with (directory / 'sender_maps.npz').open('xb') as f:
        np.savez_compressed(f, mse=maps)
    rows = []
    error, cells = 0., 0
    for sid in clip['source_ids']:
        fields = load_selected(archive, records, name, sid)
        status, poses = project_selected(fields)
        require(status['accepted'], 'Trace status changed')
        row = {'source_id': sid}
        for key, unit in [('parent', 10), ('child', 2)]:
            row[key] = aggregate_native(maps, poses, unit)
            check = compare(row[key], *scalar_labels(maps, fields, unit))
            require(check['pass'], 'Independent pose aggregation differs')
            cells += check['cells']
            error = max(error, check['maximum_native_mse_difference'])
        rows.append(row)
    labels = {'information_scope': 'offline_evaluation_only', 'rows': rows}
    validate_labels(labels, clip['source_ids'])
    if name in CONTROLS:
        require(labels == json.loads((EXPORT / name / 'offline_evaluation_labels.json').read_bytes()),
                'Negative control labels changed')
    save(directory / 'offline_evaluation_labels.json', labels)
    print(name, 'verified', flush=True)
    return dict(result, scalar_cells=cells, maximum_scalar_error=error)


def method():
    return {f: text_hash(PACKAGE / f) for f in ('measure.py', 'PROTOCOL.md')}


def run(originals, renditions, output):
    output.mkdir(parents=True, exist_ok=False)
    binding = verify_export(EXPORT)
    manifest = json.loads((EXPORT / 'manifest.json').read_bytes())
    runtime = manifest['runtime']
    require((platform.python_version(), np.__version__) ==
            (runtime['python_version'], runtime['numpy_version']), 'Runtime differs')
    for tool in ('ffmpeg', 'ffprobe'):
        require(sha256(Path(shutil.which(tool))) == runtime[tool]['binary_sha256'],
                'Decoder build differs')
    expected = {row['id']: row for row in verify()['plan']['private_files_checked']}
    eligible = [c for c in manifest['clips'] if c['eligible']]
    require(len(eligible) == 10 and len(manifest['clips']) == 16, 'Census differs')
    for name in ['traces'] + [c['clip'] for c in eligible]:
        path = originals / ('vr-dataset.zip' if name == 'traces' else name+'.mp4')
        require(path.stat().st_size == expected[name]['bytes'] and
                sha256(path) == expected[name]['sha256'], 'Source binding differs')
    roster = {(r['clip'], r['source_id']): r for r in load_roster()['rows']}
    with zipfile.ZipFile(originals / 'vr-dataset.zip') as archive:
        results = [measure_clip(originals / (c['clip']+'.mp4'), renditions, output,
                                c, archive, roster) for c in eligible]
    files = {f.relative_to(output).as_posix(): sha256(f) for f in output.glob('*/*')}
    require(len(files) == 20, 'Expected 20 derived files')
    save(output / 'lineage.json', dict(method=method(), baseline=binding, files=files,
         clips=results, trace_sha256=expected['traces']['sha256'],
         scope='exposed media, temporal reference sensitivity only'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('originals', 'renditions', 'output'):
        parser.add_argument('--'+key, type=Path, required=True)
    run(**vars(parser.parse_args()))
