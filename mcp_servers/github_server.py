
import os
from pathlib import Path

from dotenv import load_dotenv
from fastmcp import FastMCP
from github import Github, GithubException

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

mcp = FastMCP("Nexus GitHub Server")

github_token = os.getenv("GITHUB_TOKEN")
print("GitHub token loaded:", bool(github_token))

if not github_token:
    raise ValueError("GITHUB_TOKEN is missing from .env")

github = Github(github_token)


@mcp.tool()
def list_repositories(limit: int = 20) -> list:
    """List repositories accessible to the authenticated GitHub user."""

    try:
        repositories = github.get_user().get_repos()

        return [
            {
                "name": repo.name,
                "full_name": repo.full_name,
                "description": repo.description,
                "private": repo.private,
                "url": repo.html_url
            }
            for repo in repositories[:limit]
        ]

    except GithubException as error:
        return [{"error": str(error)}]


@mcp.tool()
def get_repository_details(repository: str) -> dict:
    """Get details of a GitHub repository using owner/repository format."""

    try:
        repo = github.get_repo(repository)

        return {
            "name": repo.name,
            "full_name": repo.full_name,
            "description": repo.description,
            "stars": repo.stargazers_count,
            "forks": repo.forks_count,
            "language": repo.language,
            "default_branch": repo.default_branch,
            "url": repo.html_url
        }

    except GithubException as error:
        return {"error": str(error)}


@mcp.tool()
def list_repository_issues(
    repository: str,
    state: str = "open",
    limit: int = 20
) -> list:
    """List issues in a repository. State can be open, closed, or all."""

    if state not in ("open", "closed", "all"):
        return [{"error": "Invalid state. Use open, closed, or all."}]

    try:
        repo = github.get_repo(repository)
        issues = repo.get_issues(state=state)

        return [
            {
                "number": issue.number,
                "title": issue.title,
                "state": issue.state,
                "url": issue.html_url
            }
            for issue in issues[:limit]
            if not issue.pull_request
        ]

    except GithubException as error:
        return [{"error": str(error)}]


@mcp.tool()
def create_repository_issue(
    repository: str,
    title: str,
    body: str
) -> dict:
    """Create a GitHub issue in a repository."""

    try:
        repo = github.get_repo(repository)
        issue = repo.create_issue(title=title, body=body)

        return {
            "success": True,
            "number": issue.number,
            "title": issue.title,
            "url": issue.html_url
        }

    except GithubException as error:
        return {"error": str(error)}


if __name__ == "__main__":
    mcp.run()
