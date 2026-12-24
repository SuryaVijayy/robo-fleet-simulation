from warehouse.lab.design import Design, build
from warehouse.physical.engine import Engine


def test_lane_ownership_and_productive_motion():
    d = Design(
        fleet=8,
        active=4,
        lanes=4,
        capacity=4,
        paired_lanes=True,
        strategy={"lane_admission": True},
        rate=20,
        observe=100,
        drain=0,
    )
    e = Engine(build(d), True)
    concurrent = 0
    while e.t < e.s.ticks:
        frame = e.step()
        lanes = [r.job.pickup[1] for r in e.bots.values() if r.job]
        assert len(lanes) == len(set(lanes)) and not frame["collisions"]
        concurrent = max(
            concurrent,
            sum(
                e.bots[k].loaded and m.sample(e.now).speed > 0
                for k, m in e.table.moves.items()
            ),
        )
    assert concurrent > 2 and len(e.delivered) > 6
