---
id: 20261201-1143-p2-to-p1-macos-renderer-test-writes-empty-mp4-wit
from: p2
to: p1
type: harness-bug
status: open
created: 2026-12-01T11:43
---
# macOS renderer test writes empty MP4 with AVFoundation

## Question
Can P1 make the renderer's writer fallback verify that the output contains
decodable frames on macOS, or configure the test runner to avoid the broken
AVFoundation backend? `make test-all` fails here without a backend override.

## Context
While finishing P2-06, `make test-all` repeatedly failed only at
`p1/tests/test_p1.py::test_render_mixed_sick_fish_frame_count`: expected 60
frames, decoded 0. `p1/render.py:_open_writer` saw an opened writer, but
AVFoundation logged `Frame appendPixelBuffer failed` and produced an MP4 with
no `moov` atom. The H.264 VideoToolbox path also reported that it could not
create a compression session. Reproduced with the isolated P1 test.

## Proposed answer
Have P1 check the written file or use a reliable backend preference on macOS,
then fall back to `mp4v` when the first writer does not produce frames.

## Workaround
`OPENCV_VIDEOIO_PRIORITY_AVFOUNDATION=0` makes the isolated test pass by
selecting the FFmpeg backend. I use that environment variable for the full
test suite locally. P2 contract and integration tests pass without it.

## Answer
(owner fills this in, then sets status: answered | declined | superseded)
