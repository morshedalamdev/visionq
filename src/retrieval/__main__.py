import argparse

from retrieval import retrieve

parser = argparse.ArgumentParser(description="Search the active VisionQ help revisions")
parser.add_argument("question")
print(retrieve(parser.parse_args().question).model_dump_json(indent=2))
