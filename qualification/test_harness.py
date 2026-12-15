import unittest

from score import choose, one, summarize, validate


def sample(i):
    box = dict(class_id=i % 3, xywh=[0, 0, 6, 6])
    return dict(piece=f"piece{i}", sha256=f"synthetic{i}", reviewed=True,
                split="qualification", width=10, height=10, status="succeeded",
                references=[box] if i%3 < 2 else [],
                predictions=[dict(box,score=.8)] if i%3 < 2 else [])


class Harness(unittest.TestCase):
    def test_matching(self):
        r = sample(0)
        r["predictions"] *= 2
        r["predictions"].append(dict(class_id=1,score=.9,xywh=[0,0,6,6]))
        self.assertEqual(one(r, 0, .8), (1,1,0))
        self.assertEqual(one(r, 1, .8), (0,1,0))
        self.assertEqual(one(r, 0, .81), (0,0,1))
        self.assertEqual(choose([r], 0), .8)

    def test_controls_and_leakage(self):
        rows = [sample(i) for i in range(150)]
        validate(rows, "qualification")
        rows[2]["predictions"] = rows[0]["predictions"] + rows[1]["predictions"]
        result = summarize(rows,[.5,.5])
        self.assertEqual(result["clean"]["per_class"], [1,1])
        self.assertEqual(result["clean"]["any"], 1)
        with self.assertRaises(ValueError):
            validate(rows,"qualification", {"piece0"})
        with self.assertRaises(ValueError):
            validate(rows[:-1],"qualification")
        rows[2]["reviewed"] = False
        with self.assertRaises(ValueError):
            validate(rows,"qualification")


if __name__ == "__main__":
    unittest.main()
