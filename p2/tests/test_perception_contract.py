from core import fixtures
from core.schemas import validate_trackset
from p2.perception import Perception


def test_perception_handles_seed_and_degenerate_clips():
    stage = Perception()
    for clip in fixtures.seed_clips() + [fixtures.empty_clip(), fixtures.missing_file_clip()]:
        output = stage.run(clip)
        assert not validate_trackset(output, clip), clip.clip_id
        assert output.meta["stride"] >= 1
        assert output.meta["n_frames_processed"] >= 0

