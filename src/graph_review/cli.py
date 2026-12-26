import argparse

from graph_review import agents, graph_loader, vectors


def main():
    parser = argparse.ArgumentParser(
        prog="graphreview", description="Review code changes with GraphRAG"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("index", help="Load the code into Neo4j and Qdrant")
    sub.add_parser("review", help="Review the current git diff")
    sub.add_parser("benchmark", help="Run the planted-bug benchmark")
    args = parser.parse_args()

    if args.command == "index":
        graph_loader.main()
        vectors.main()
    elif args.command == "review":
        agents.main()
    elif args.command == "benchmark":
        # MLflow is a dev dependency, so only import it when it is needed.
        from graph_review import benchmark

        benchmark.main()
