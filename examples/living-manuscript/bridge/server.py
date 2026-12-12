"""Optional semantic comparison for a paper-specific FastMCP server."""
from fastmcp import FastMCP
from rde.claims import compare_claims

server = FastMCP("Paper result review")


@server.tool
def audit_result(before: dict, after: dict) -> dict:
    """Compare a frozen scientific reference and a new result snapshot."""
    return compare_claims(before, after)


if __name__ == "__main__":
    server.run(transport="stdio")
