from ..physical.capacity import analyze
from ..physical.engine import Engine
from .design import Design, build


def measure(job, path):
    d = Design(**job["config"], seed=job["seed"])
    e = Engine(build(d), True).run()
    return {"metrics": analyze(e, d.warm, d.warm + d.observe)["summary"]}
