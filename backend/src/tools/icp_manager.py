"""ICP Manager CLI for BDS-001.

Provides create, list, show, and supersede operations on ICP definitions.

Usage:
    python -m src.tools.icp_manager create \\
        --name "SME Legal Firms UK" \\
        --industries "legal" "professional_services" \\
        --regions "UK" "GB" \\
        --size-min 10 \\
        --size-max 200 \\
        --business-models "b2b" "b2c" \\
        --sales-manager-id "sm-001"

    python -m src.tools.icp_manager list
    python -m src.tools.icp_manager list --sales-manager-id sm-001
    python -m src.tools.icp_manager show <icp-id>
    python -m src.tools.icp_manager supersede <old-icp-id> --name "Updated Name"
"""
from __future__ import annotations

import argparse
import json
import sys

from src.config import load_config
from src.memory.db import init_pool
from src.memory.repositories.icp import ICPRepository
from src.utils.logging import configure_root_logger, get_logger

log = get_logger(__name__)


def _print_icp(icp: dict) -> None:
    """Pretty-print a single ICP record."""
    print(f"\n{'─' * 60}")
    print(f"  ID:              {icp['id']}")
    print(f"  Name:            {icp['name']}")
    print(f"  Version:         v{icp['version']}")
    print(f"  Industries:      {', '.join(icp.get('target_industries', []))}")
    print(f"  Regions:         {', '.join(icp.get('target_regions', []))}")
    size_min = icp.get('size_range_min') or '—'
    size_max = icp.get('size_range_max') or '—'
    print(f"  Size Range:      {size_min} – {size_max} employees")
    print(f"  Business Models: {', '.join(icp.get('business_model_types', []))}")
    print(f"  Sales Manager:   {icp.get('created_by', '—')}")
    print(f"  Active:          {'Yes' if icp.get('superseded_at') is None else 'No (superseded)'}")
    if icp.get('exclusion_rules'):
        print(f"  Exclusions:      {', '.join(icp['exclusion_rules'])}")
    if icp.get('custom_rules'):
        print(f"  Custom Rules:    {', '.join(icp['custom_rules'])}")
    print(f"{'─' * 60}\n")


def cmd_create(args: argparse.Namespace, repo: ICPRepository) -> None:
    icp = repo.create(
        name=args.name,
        target_industries=args.industries,
        target_regions=args.regions,
        created_by=args.sales_manager_id,
        size_range_min=args.size_min,
        size_range_max=args.size_max,
        business_model_types=args.business_models or [],
        exclusion_rules=args.exclusion_rules or [],
        custom_rules=args.custom_rules or [],
    )
    print(f"\nICP created successfully.")
    _print_icp(icp)


def cmd_list(args: argparse.Namespace, repo: ICPRepository) -> None:
    icps = repo.list_active(created_by=getattr(args, "sales_manager_id", None))
    if not icps:
        print("\nNo active ICP definitions found.")
        return
    print(f"\n{len(icps)} active ICP definition(s):")
    for icp in icps:
        _print_icp(icp)


def cmd_show(args: argparse.Namespace, repo: ICPRepository) -> None:
    try:
        icp = repo.get_by_id(args.icp_id)
    except ValueError as e:
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(1)
    _print_icp(icp)


def cmd_supersede(args: argparse.Namespace, repo: ICPRepository) -> None:
    updates: dict = {}
    if args.name:
        updates["name"] = args.name
    if args.industries:
        updates["target_industries"] = args.industries
    if args.regions:
        updates["target_regions"] = args.regions
    if args.size_min is not None:
        updates["size_range_min"] = args.size_min
    if args.size_max is not None:
        updates["size_range_max"] = args.size_max
    if args.business_models:
        updates["business_model_types"] = args.business_models
    if args.exclusion_rules:
        updates["exclusion_rules"] = args.exclusion_rules
    if args.custom_rules:
        updates["custom_rules"] = args.custom_rules

    if not updates:
        print("\nError: At least one field to update must be provided.", file=sys.stderr)
        sys.exit(1)

    new_icp = repo.version_update(
        existing_icp_id=args.icp_id,
        **updates,
    )
    print(f"\nICP superseded. New version created:")
    _print_icp(new_icp)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.tools.icp_manager",
        description="Manage ICP (Ideal Customer Profile) definitions for BDS-001",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- create ---
    create_p = subparsers.add_parser("create", help="Create a new ICP definition")
    create_p.add_argument("--name", required=True, help="ICP display name")
    create_p.add_argument("--industries", nargs="+", required=True, metavar="INDUSTRY",
                          help="Target industry slugs (e.g. legal professional_services)")
    create_p.add_argument("--regions", nargs="+", required=True, metavar="REGION",
                          help="Target geographic regions (e.g. UK GB)")
    create_p.add_argument("--size-min", type=int, default=None, metavar="N",
                          help="Minimum employee count")
    create_p.add_argument("--size-max", type=int, default=None, metavar="N",
                          help="Maximum employee count")
    create_p.add_argument("--business-models", nargs="+", default=None, metavar="MODEL",
                          help="Business model types (e.g. b2b b2c)")
    create_p.add_argument("--sales-manager-id", required=True, metavar="ID",
                          help="Sales Manager user ID")
    create_p.add_argument("--exclusion-rules", nargs="+", default=None, metavar="RULE",
                          help="Exclusion rules (e.g. 'no startups under 2 years old')")
    create_p.add_argument("--custom-rules", nargs="+", default=None, metavar="RULE",
                          help="Custom qualification rules")

    # --- list ---
    list_p = subparsers.add_parser("list", help="List active ICP definitions")
    list_p.add_argument("--sales-manager-id", default=None, metavar="ID",
                        help="Filter by Sales Manager ID")

    # --- show ---
    show_p = subparsers.add_parser("show", help="Show details for a specific ICP")
    show_p.add_argument("icp_id", metavar="ICP_ID", help="ICP UUID")

    # --- supersede ---
    sup_p = subparsers.add_parser("supersede", help="Version-update an existing ICP definition")
    sup_p.add_argument("icp_id", metavar="ICP_ID", help="Existing ICP UUID to supersede")
    sup_p.add_argument("--name", default=None)
    sup_p.add_argument("--industries", nargs="+", default=None, metavar="INDUSTRY")
    sup_p.add_argument("--regions", nargs="+", default=None, metavar="REGION")
    sup_p.add_argument("--size-min", type=int, default=None, metavar="N")
    sup_p.add_argument("--size-max", type=int, default=None, metavar="N")
    sup_p.add_argument("--business-models", nargs="+", default=None, metavar="MODEL")
    sup_p.add_argument("--exclusion-rules", nargs="+", default=None, metavar="RULE")
    sup_p.add_argument("--custom-rules", nargs="+", default=None, metavar="RULE")

    return parser


def main() -> None:
    configure_root_logger("INFO")
    parser = build_parser()
    args = parser.parse_args()

    config = load_config()
    init_pool(config.postgres_dsn)
    repo = ICPRepository()

    dispatch = {
        "create": cmd_create,
        "list": cmd_list,
        "show": cmd_show,
        "supersede": cmd_supersede,
    }
    handler = dispatch.get(args.command)
    if not handler:
        parser.print_help()
        sys.exit(1)

    handler(args, repo)


if __name__ == "__main__":
    main()
