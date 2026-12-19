"""Owner-controlled Olostep astronomy research, separate from scam analysis."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path


def parser_for(sources, topics):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    research = commands.add_parser("research", help="research a reviewed astronomy topic")
    research.add_argument("--source", choices=sorted(sources), required=True)
    research.add_argument("--topic", choices=sorted(topics), required=True)
    research.add_argument("--confirm-paid-request", action="store_true")
    commands.add_parser("status", help="show configuration without making a request")
    return parser


async def run(args, agent_type, sources, topics, environment):
    if args.command == "status":
        return {"agent":"Stargazing","provider":"Olostep",
                "configured":bool(environment.get("OLOSTEP_API_KEY")),
                "enabled":environment.get("OLOSTEP_STARGAZING_ENABLED")=="true",
                "topics":sorted(topics),"sources":list(sources)}
    if environment.get("OLOSTEP_STARGAZING_ENABLED") != "true":
        raise PermissionError("Stargazing research is disabled")
    if not args.confirm_paid_request:
        raise PermissionError("Pass --confirm-paid-request to authorize a paid request")
    key=environment.get("OLOSTEP_API_KEY","").strip()
    if not key:
        raise PermissionError("OLOSTEP_API_KEY is required in this owner shell")
    return await agent_type(key).research(args.source,args.topic)


def main():
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root))
    from backend.app.stargazing import StargazingAgent, SOURCES, PARAMETERS
    parser=parser_for(SOURCES,PARAMETERS)
    args=parser.parse_args()
    try:
        result=asyncio.run(run(args,StargazingAgent,SOURCES,PARAMETERS,os.environ))
    except (PermissionError,ValueError,RuntimeError,OSError) as error:
        parser.error(str(error))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
