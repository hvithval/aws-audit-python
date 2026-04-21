import typer
import boto3
from dataclasses import dataclass, field

ENGINES = [
    "aurora-mysql",
    "aurora-postgresql",
    "mariadb",
    "mysql",
    "postgres",
    "sqlserver-ee",
    "sqlserver-se",
    "sqlserver-ex",
    "sqlserver-web",
]

# Known unsupported/EOL major versions (even if AWS still lists them)
# Update this list as versions reach EOL
UNSUPPORTED_VERSIONS = {
    "mysql": ["5.7"],
    "aurora-mysql": ["5.7"],  # Aurora MySQL 2.x is MySQL 5.7 compatible
    "postgres": ["9", "10", "11"],
    "aurora-postgresql": ["9", "10", "11"],
    "mariadb": ["10.3", "10.4"],
}


def parse_version(v):
    """Convert version string to tuple for sorting."""
    try:
        return tuple(int(x) for x in v.replace("-", ".").split("."))
    except:
        return (0,)


def is_version_eol(engine: str, version: str) -> bool:
    """Check if a version is in our known EOL list."""
    if engine not in UNSUPPORTED_VERSIONS:
        return False

    for eol_version in UNSUPPORTED_VERSIONS[engine]:
        # Check if version starts with the EOL major version
        if version.startswith(eol_version + ".") or version.startswith(
            eol_version + ".mysql"
        ):
            return True
    return False


@dataclass
class EngineInfo:
    versions: list[str] = field(default_factory=list)
    latest: str = ""

    def is_available(self, ver: str) -> bool:
        return ver in self.versions

    def is_latest(self, ver: str) -> bool:
        return ver == self.latest

    def is_outdated(self, ver: str) -> bool:
        return self.is_available(ver) and not self.is_latest(ver)

    def get_latest_supported(self, engine: str) -> str:
        """Get latest version that's not EOL."""
        for ver in reversed(self.versions):
            if not is_version_eol(engine, ver):
                return ver
        return self.latest


def get_available_engine_versions(session) -> dict[str, EngineInfo]:
    """Fetch all available (supported) versions for each engine."""
    rds_client = session.client("rds")
    engine_data: dict[str, EngineInfo] = {}

    for engine_name in ENGINES:
        paginator = rds_client.get_paginator("describe_db_engine_versions")
        page_iterator = paginator.paginate(
            Engine=engine_name, Filters=[{"Name": "status", "Values": ["available"]}]
        )

        versions = []
        for page in page_iterator:
            for v in page["DBEngineVersions"]:
                versions.append(v["EngineVersion"])

        if versions:
            versions.sort(key=parse_version)
            engine_data[engine_name] = EngineInfo(
                versions=versions, latest=versions[-1]
            )

    return engine_data


def print_db_status(identifier: str, engine: str, current_ver: str, info: EngineInfo):
    """Print database status with appropriate icon based on support level."""

    # First check if it's a known EOL version
    if is_version_eol(engine, current_ver):
        # ⚠️ END OF LIFE - critical warning
        latest_supported = info.get_latest_supported(engine)
        typer.echo(f"  ⚠️  {identifier}")
        typer.echo(f"       Engine: {engine} {current_ver}")
        typer.echo(f"       Status: ⛔ END OF LIFE - upgrade required!")
        typer.echo(f"       Recommended: {latest_supported}")
        return

    if info.is_latest(current_ver):
        # ✅ On latest version
        typer.echo(f"  ✅ {identifier}")
        typer.echo(f"       Engine: {engine} {current_ver}")
        typer.echo(f"       Status: Latest version - no action needed")

    elif info.is_available(current_ver):
        # 🔄 Supported but not latest - mild warning
        typer.echo(f"  🔄 {identifier}")
        typer.echo(f"       Engine: {engine} {current_ver}")
        typer.echo(f"       Status: Supported - upgrade available")
        typer.echo(f"       Latest: {info.latest}")

    else:
        # ❌ Not in available list at all
        typer.echo(f"  ⚠️  {identifier}")
        typer.echo(f"       Engine: {engine} {current_ver}")
        typer.echo(f"       Status: ⛔ NOT SUPPORTED - upgrade required!")
        typer.echo(f"       Latest: {info.latest}")


def audit_rds(session):
    """RDS audit - check versions against available."""
    typer.echo("Auditing RDS...")

    # Get available versions
    typer.echo("Fetching available engine versions from AWS...\n")
    available = get_available_engine_versions(session)

    # Counters for summary
    summary = {"latest": [], "supported": [], "eol": [], "unknown": []}

    rds_client = session.client("rds")

    # Check non-Aurora instances
    typer.echo("━" * 60)
    typer.echo("📦 RDS INSTANCES")
    typer.echo("━" * 60)

    paginator = rds_client.get_paginator("describe_db_instances")
    found_instances = False

    for page in paginator.paginate():
        for db in page["DBInstances"]:
            engine = db["Engine"]

            # Skip Aurora (handled separately)
            if "aurora" in engine.lower():
                continue

            found_instances = True
            current_ver = db["EngineVersion"]
            identifier = db["DBInstanceIdentifier"]

            if engine in available:
                info = available[engine]
                print_db_status(identifier, engine, current_ver, info)

                # Track for summary
                if is_version_eol(engine, current_ver):
                    summary["eol"].append(identifier)
                elif info.is_latest(current_ver):
                    summary["latest"].append(identifier)
                else:
                    summary["supported"].append(identifier)
            else:
                typer.echo(f"  ❓ {identifier}")
                typer.echo(f"       Engine: {engine} {current_ver}")
                typer.echo(f"       Status: Unknown engine type")
                summary["unknown"].append(identifier)

            typer.echo()

    if not found_instances:
        typer.echo("  No RDS instances found.\n")

    # Check Aurora clusters
    typer.echo("━" * 60)
    typer.echo("🌐 AURORA CLUSTERS")
    typer.echo("━" * 60)

    paginator = rds_client.get_paginator("describe_db_clusters")
    found_clusters = False

    for page in paginator.paginate():
        for cluster in page["DBClusters"]:
            found_clusters = True
            engine = cluster["Engine"]
            current_ver = cluster["EngineVersion"]
            identifier = cluster["DBClusterIdentifier"]

            if engine in available:
                info = available[engine]
                print_db_status(identifier, engine, current_ver, info)

                # Track for summary
                if is_version_eol(engine, current_ver):
                    summary["eol"].append(identifier)
                elif info.is_latest(current_ver):
                    summary["latest"].append(identifier)
                else:
                    summary["supported"].append(identifier)
            else:
                typer.echo(f"  ❓ {identifier}")
                typer.echo(f"       Engine: {engine} {current_ver}")
                typer.echo(f"       Status: Unknown engine type")
                summary["unknown"].append(identifier)

            typer.echo()

    if not found_clusters:
        typer.echo("  No Aurora clusters found.\n")

    # Print summary
    typer.echo("━" * 60)
    typer.echo("📊 SUMMARY")
    typer.echo("━" * 60)
    total = (
        len(summary["latest"])
        + len(summary["supported"])
        + len(summary["eol"])
        + len(summary["unknown"])
    )

    typer.echo(f"  Total databases: {total}")
    typer.echo(f"  ✅ Latest:              {len(summary['latest'])}")
    typer.echo(f"  🔄 Supported (upgrade): {len(summary['supported'])}")
    typer.echo(f"  ⚠️  End of Life:         {len(summary['eol'])}")

    if summary["eol"]:
        typer.echo(
            "\n  ⛔ CRITICAL - These databases are END OF LIFE and require immediate upgrade:"
        )
        for db in summary["eol"]:
            typer.echo(f"     • {db}")

    typer.echo()
