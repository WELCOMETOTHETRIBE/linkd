"""Optional CLI for running scrape jobs and searching database"""
import typer
import asyncio
from app.db.crud import create_job, search_candidates
from app.workflow import run_scrape_job
import json

app = typer.Typer()


@app.command()
def run_job(query: str):
    """Create a job and run it immediately in the foreground"""
    typer.echo(f"Creating job with query: {query}")
    job = create_job(query)
    typer.echo(f"Job {job.id} created. Running...")
    asyncio.run(run_scrape_job(job.id))
    typer.echo(f"Job {job.id} completed!")


@app.command()
def search_db(
    text: str | None = typer.Option(None, "--text", "-t", help="Search text"),
    role: str | None = typer.Option(None, "--role", "-r", help="Filter by role"),
    location: str | None = typer.Option(None, "--location", "-l", help="Filter by location"),
    job_id: int | None = typer.Option(None, "--job-id", "-j", help="Filter by job ID"),
):
    """Search candidates in the database"""
    candidates = search_candidates(q=text, role=role, location=location, job_id=job_id)
    
    if not candidates:
        typer.echo("No candidates found.")
        return
    
    typer.echo(f"Found {len(candidates)} candidates:\n")
    for c in candidates:
        typer.echo(f"  ID: {c.id}")
        typer.echo(f"  Name: {c.candidate_name}")
        typer.echo(f"  Role: {c.role or 'N/A'}")
        typer.echo(f"  Location: {c.location or 'N/A'}")
        typer.echo(f"  Email: {c.email or 'N/A'}")
        typer.echo(f"  Profile: {c.profile_url}")
        typer.echo("")


@app.command()
def export(
    text: str | None = typer.Option(None, "--text", "-t", help="Search text"),
    role: str | None = typer.Option(None, "--role", "-r", help="Filter by role"),
    location: str | None = typer.Option(None, "--location", "-l", help="Filter by location"),
    job_id: int | None = typer.Option(None, "--job-id", "-j", help="Filter by job ID"),
    output: str = typer.Option("candidates.csv", "--output", "-o", help="Output file path"),
):
    """Export candidates to CSV"""
    import csv
    
    candidates = search_candidates(q=text, role=role, location=location, job_id=job_id)
    
    if not candidates:
        typer.echo("No candidates found.")
        return
    
    with open(output, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "ID", "Name", "Role", "Location", "Email", "Phone",
            "Profile URL", "Job ID", "Created At"
        ])
        
        for c in candidates:
            writer.writerow([
                c.id,
                c.candidate_name,
                c.role or "",
                c.location or "",
                c.email or "",
                c.phone or "",
                c.profile_url,
                c.job_id,
                c.created_at.isoformat() if c.created_at else ""
            ])
    
    typer.echo(f"Exported {len(candidates)} candidates to {output}")


if __name__ == "__main__":
    app()

