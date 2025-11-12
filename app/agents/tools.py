"""Tools for LangGraph agent."""

from typing import Any

from github import Github
from langchain.tools import tool
from loguru import logger

from app.config import get_settings
from app.redis_client import cache_get, cache_set

settings = get_settings()
github_client = Github(settings.github_token)


@tool
def search_github_repositories(query: str, max_results: int = 3) -> list[dict]:
    """
    Search GitHub for repositories matching the query.
    Returns top repositories sorted by stars.
    
    Args:
        query: Search query (e.g., "FastAPI production best practices")
        max_results: Maximum number of repositories to return (default: 3, max: 3)
        
    Returns:
        List of repository information dictionaries with name, stars, description, URL, etc.
    """
    cache_key = f"github_search:{query}:{max_results}"
    cached = cache_get(cache_key)
    if cached:
        logger.info(f"Cache hit for GitHub search: {query}")
        return cached
    
    try:
        repos = github_client.search_repositories(
            query=query,
            sort="stars",
            order="desc",
        )
        
        results = []
        for i, repo in enumerate(repos[:max_results]):
            results.append({
                "name": repo.name,
                "full_name": repo.full_name,
                "description": repo.description,
                "stars": repo.stargazers_count,
                "forks": repo.forks_count,
                "language": repo.language,
                "url": repo.html_url,
                "clone_url": repo.clone_url,
                "created_at": repo.created_at.isoformat() if repo.created_at else None,
                "updated_at": repo.updated_at.isoformat() if repo.updated_at else None,
            })
            logger.info(f"Found repo: {repo.full_name} ({repo.stargazers_count} stars)")
        
        cache_set(cache_key, results, ttl=3600)  # Cache for 1 hour
        return results
    except Exception as e:
        logger.error(f"GitHub search error: {e}")
        return []


@tool
def analyze_repository_structure(repo_url: str) -> dict:
    """
    Analyze repository structure and extract key files and metadata.
    
    Args:
        repo_url: Repository URL in format "owner/repo" (e.g., "tiangolo/fastapi")
        
    Returns:
        Dictionary with repository structure, topics, README content, and file list
    """
    cache_key = f"repo_structure:{repo_url}"
    cached = cache_get(cache_key)
    if cached:
        logger.info(f"Cache hit for repo structure: {repo_url}")
        return cached
    
    try:
        repo = github_client.get_repo(repo_url)
        
        # Get important files
        important_files = []
        try:
            contents = repo.get_contents("")
            for content in contents:
                if content.type == "file":
                    filename = content.name.lower()
                    if any(
                        filename.endswith(ext)
                        for ext in [".py", ".js", ".ts", ".go", ".rs", ".java", ".md", ".yml", ".yaml", ".toml"]
                    ):
                        important_files.append({
                            "name": content.name,
                            "path": content.path,
                            "size": content.size,
                            "url": content.html_url,
                        })
        except Exception as e:
            logger.warning(f"Error getting repo contents: {e}")
        
        structure = {
            "name": repo.name,
            "full_name": repo.full_name,
            "description": repo.description,
            "language": repo.language,
            "topics": repo.get_topics(),
            "structure": important_files[:20],  # Limit to 20 files
            "readme": None,
        }
        
        # Try to get README
        try:
            readme = repo.get_readme()
            structure["readme"] = readme.decoded_content.decode("utf-8")[:5000]  # Limit size
        except Exception:
            pass
        
        cache_set(cache_key, structure, ttl=3600)
        return structure
    except Exception as e:
        logger.error(f"Repository analysis error: {e}")
        return {"error": str(e)}


@tool
def get_repository_code_samples(repo_url: str, file_paths: list[str]) -> dict:
    """
    Get code samples from specific files in a repository.
    
    Args:
        repo_url: Repository URL in format "owner/repo"
        file_paths: List of file paths to retrieve (e.g., ["main.py", "app/config.py"])
        
    Returns:
        Dictionary mapping file paths to code content (max 10KB per file)
    """
    cache_key = f"repo_code:{repo_url}:{','.join(sorted(file_paths))}"
    cached = cache_get(cache_key)
    if cached:
        logger.info(f"Cache hit for repo code: {repo_url}")
        return cached
    
    try:
        repo = github_client.get_repo(repo_url)
        code_samples = {}
        
        for file_path in file_paths[:10]:  # Limit to 10 files
            try:
                content = repo.get_contents(file_path)
                if content.size < 50000:  # Only get files < 50KB
                    code_samples[file_path] = content.decoded_content.decode("utf-8")[:10000]  # Limit to 10KB
            except Exception as e:
                logger.warning(f"Error getting file {file_path}: {e}")
                continue
        
        cache_set(cache_key, code_samples, ttl=3600)
        return code_samples
    except Exception as e:
        logger.error(f"Code sample retrieval error: {e}")
        return {}


@tool
def synthesize_patterns(analyzed_repos: list[dict]) -> dict:
    """
    Synthesize patterns and best practices from analyzed repositories.
    This is a deterministic function that extracts common patterns.
    
    Args:
        analyzed_repos: List of analyzed repository dictionaries
        
    Returns:
        Dictionary with patterns, best_practices, and architecture notes
    """
    patterns = []
    best_practices = []
    common_files = set()
    common_topics = set()
    
    for analyzed in analyzed_repos:
        structure = analyzed.get("structure", {})
        repo_name = analyzed.get("repo", {}).get("full_name", "unknown")
        
        # Extract file patterns
        file_structure = structure.get("structure", [])
        for f in file_structure:
            common_files.add(f["name"])
        
        # Extract topics
        topics = structure.get("topics", [])
        for topic in topics:
            common_topics.add(topic)
        
        # Extract best practices from README
        readme = structure.get("readme", "")
        if readme and ("best practice" in readme.lower() or "best practices" in readme.lower()):
            best_practices.append(f"From {repo_name}: See README for best practices")
    
    return {
        "patterns": patterns,
        "best_practices": best_practices[:10],
        "common_files": list(common_files)[:20],
        "common_topics": list(common_topics)[:10],
    }


@tool
def calculate_quality_score(tutorial_content: dict, errors: list[str]) -> float:
    """
    Calculate quality score for the generated tutorial.
    
    Args:
        tutorial_content: Dictionary with tutorial content
        errors: List of error messages
        
    Returns:
        Quality score from 0 to 100
    """
    score = 100.0
    
    # Deduct points for errors
    score -= len(errors) * 10
    
    # Check completeness
    sections = tutorial_content.get("sections", [])
    if len(sections) < 3:
        score -= 20
    
    # Check content quality
    for section in sections:
        content = section.get("generated_content", "")
        if len(content) < 100:
            score -= 5
    
    return max(0, min(100, score))
