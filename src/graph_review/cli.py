import argparse
import os

from graph_review import agents, graph_loader, vectors


def main():
    parser = argparse.ArgumentParser(
        prog="graphreview", description="Review code changes with GraphRAG"
    )
    project = argparse.ArgumentParser(add_help=False)
    project.add_argument("--repo", help="git folder of the project (default: the demo shop)")
    project.add_argument("--source", help="folder inside the project to read, such as src")

    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("index", parents=[project], help="Load the code into Neo4j and Qdrant")
    review = sub.add_parser("review", parents=[project], help="Review the current git diff")
    review.add_argument("--base", help="compare with this branch or commit, such as main")
    sub.add_parser("benchmark", help="Run the planted-bug benchmark")
    real = sub.add_parser("benchmark-real", help="Run the benchmark on real bugs")
    real.add_argument("--limit", type=int, help="review only the first N bugs")
    real.add_argument("--all-modes", action="store_true", help="also test graph and vector alone")
    args = parser.parse_args()

    if getattr(args, "repo", None):
        os.environ["GRAPHREVIEW_REPO"] = args.repo
        os.environ["GRAPHREVIEW_SOURCE"] = args.source or "."
    elif getattr(args, "source", None):
        os.environ["GRAPHREVIEW_SOURCE"] = args.source
    if getattr(args, "base", None):
        os.environ["GRAPHREVIEW_BASE"] = args.base

    if args.command == "index":
        graph_loader.main()
        vectors.main()
    elif args.command == "review":
        agents.main()
    elif args.command == "benchmark":
        # MLflow is a dev dependency, so only import it when it is needed.
        from graph_review import benchmark

        benchmark.main()
    elif args.command == "benchmark-real":
        from graph_review import real_benchmark

        real_benchmark.main(limit=args.limit, all_modes=args.all_modes)
