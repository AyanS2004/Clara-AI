#!/usr/bin/env python3
"""
Clara AI - CLI Entry Point

Zero-cost automation pipeline for converting demo call transcripts
into Retell AI agent configurations.

Usage:
    python main.py process-demo <transcript>
    python main.py process-onboarding <transcript> <account_id>
    python main.py batch-process <demo_dir> <onboarding_dir>
"""

import json
import logging
import sys
from pathlib import Path
from typing import Optional

try:
    import click
except ImportError:
    print("Error: click is required. Install with: pip install click")
    sys.exit(1)

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.extractor import HybridExtractor, LLMConfig
from scripts.generators import AccountMemoGenerator, AgentSpecGenerator
from scripts.storage import FileStore
from scripts.diff import MemoMerger, ChangelogGenerator
from scripts.task_tracker import get_tracker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("clara")


class ClaraProcessor:
    """
    Main processor for Clara AI pipelines.
    """

    def __init__(
        self,
        output_dir: str = "outputs/accounts",
        template_dir: str = "templates",
        llm_enabled: bool = True
    ):
        """
        Initialize the processor.

        Args:
            output_dir: Directory for output files
            template_dir: Directory containing templates
            llm_enabled: Whether to enable LLM extraction
        """
        self.output_dir = Path(output_dir)
        self.template_dir = Path(template_dir)
        self.llm_enabled = llm_enabled

        # Initialize components
        self.extractor = HybridExtractor(LLMConfig() if llm_enabled else None)
        self.memo_generator = AccountMemoGenerator()
        self.spec_generator = AgentSpecGenerator(str(self.template_dir))
        self.file_store = FileStore(str(self.output_dir))
        self.merger = MemoMerger()
        self.changelog_gen = ChangelogGenerator()

    def process_demo(self, transcript_path: str, account_id: Optional[str] = None) -> dict:
        """
        Process a demo call transcript to generate v1 agent configuration.

        Args:
            transcript_path: Path to transcript file
            account_id: Optional account ID override

        Returns:
            Dict with processing results
        """
        transcript_path = Path(transcript_path)
        logger.info(f"Processing demo transcript: {transcript_path}")

        # Read transcript
        if not transcript_path.exists():
            raise FileNotFoundError(f"Transcript not found: {transcript_path}")

        with open(transcript_path, 'r', encoding='utf-8') as f:
            transcript = f.read()

        # Extract data
        logger.info("Extracting data from transcript...")
        extracted = self.extractor.extract(transcript, use_llm=self.llm_enabled)
        logger.info(f"Extraction method: {extracted['extraction_method']}")

        # Generate account memo
        logger.info("Generating account memo...")
        memo = self.memo_generator.generate(extracted, str(transcript_path))

        # Override account_id if provided
        if account_id:
            memo.account_id = account_id

        # Generate agent spec
        logger.info("Generating agent specification...")
        spec = self.spec_generator.generate(memo)

        # Save outputs
        logger.info(f"Saving outputs for account: {memo.account_id}")
        memo_path = self.file_store.save_account_memo(memo.account_id, memo, "v1")
        spec_path = self.file_store.save_agent_spec(memo.account_id, spec, "v1")

        output_files = {
            "account_memo": str(memo_path),
            "agent_spec": str(spec_path)
        }

        # Create tracking task
        logger.info("Creating tracking task...")
        tracker = get_tracker(str(self.output_dir.parent))
        tracker.create_demo_task(
            account_id=memo.account_id,
            questions=memo.questions_or_unknowns,
            output_files=output_files
        )

        return {
            "success": True,
            "account_id": memo.account_id,
            "version": "v1",
            "extraction_method": extracted['extraction_method'],
            "output_files": output_files,
            "questions_or_unknowns": memo.questions_or_unknowns
        }

    def process_onboarding(self, transcript_path: str, account_id: str) -> dict:
        """
        Process an onboarding call transcript to generate v2 configuration.

        Args:
            transcript_path: Path to transcript file
            account_id: Account ID to update

        Returns:
            Dict with processing results
        """
        transcript_path = Path(transcript_path)
        logger.info(f"Processing onboarding transcript: {transcript_path}")
        logger.info(f"Updating account: {account_id}")

        # Verify v1 exists
        v1_memo = self.file_store.load_account_memo(account_id, "v1")
        if not v1_memo:
            raise ValueError(f"No v1 memo found for account: {account_id}")

        # Read transcript
        if not transcript_path.exists():
            raise FileNotFoundError(f"Transcript not found: {transcript_path}")

        with open(transcript_path, 'r', encoding='utf-8') as f:
            transcript = f.read()

        # Extract data
        logger.info("Extracting data from onboarding transcript...")
        extracted = self.extractor.extract(transcript, use_llm=self.llm_enabled)

        # Merge v1 with onboarding data
        logger.info("Merging v1 memo with onboarding data...")
        v2_memo, changes = self.merger.merge(v1_memo, extracted)

        # Generate changelog
        logger.info("Generating changelog...")
        changelog = self.changelog_gen.generate(
            v1_memo, v2_memo, changes,
            source_files={"v1": str(transcript_path.stem), "v2": str(transcript_path.name)}
        )

        # Generate updated agent spec
        logger.info("Generating v2 agent specification...")
        spec = self.spec_generator.generate(v2_memo)
        spec.version = "v2"

        # Save outputs
        logger.info(f"Saving v2 outputs for account: {account_id}")
        memo_path = self.file_store.save_account_memo(account_id, v2_memo, "v2")
        spec_path = self.file_store.save_agent_spec(account_id, spec, "v2")
        changelog_json, changelog_md = self.file_store.save_changelog(account_id, changelog, "v2")

        output_files = {
            "account_memo": str(memo_path),
            "agent_spec": str(spec_path),
            "changelog_json": str(changelog_json),
            "changelog_md": str(changelog_md)
        }

        # Create tracking task
        logger.info("Creating tracking task...")
        tracker = get_tracker(str(self.output_dir.parent))
        tracker.create_onboarding_task(
            account_id=account_id,
            changes_count=len(changes),
            questions_resolved=changelog.get("questions_resolved", []),
            new_questions=v2_memo.get("questions_or_unknowns", []),
            output_files=output_files
        )

        return {
            "success": True,
            "account_id": account_id,
            "version": "v2",
            "changes_count": len(changes),
            "output_files": output_files,
            "questions_resolved": changelog.get("questions_resolved", []),
            "new_questions": v2_memo.get("questions_or_unknowns", [])
        }

    def batch_process(
        self,
        demo_dir: str,
        onboarding_dir: str,
        mapping: Optional[dict] = None
    ) -> dict:
        """
        Process multiple demo and onboarding transcripts.

        Args:
            demo_dir: Directory containing demo transcripts
            onboarding_dir: Directory containing onboarding transcripts
            mapping: Optional dict mapping demo files to onboarding files

        Returns:
            Dict with batch processing results
        """
        demo_dir = Path(demo_dir)
        onboarding_dir = Path(onboarding_dir)

        results = {
            "success": True,
            "processed": [],
            "errors": [],
            "summary": {
                "total_demos": 0,
                "total_onboardings": 0,
                "successful": 0,
                "failed": 0
            }
        }

        # Find demo files
        demo_files = list(demo_dir.glob("*.txt")) + list(demo_dir.glob("*.md"))
        results["summary"]["total_demos"] = len(demo_files)

        logger.info(f"Found {len(demo_files)} demo transcripts")

        # Process demos
        account_mapping = {}  # filename -> account_id
        for demo_file in demo_files:
            try:
                logger.info(f"\n{'='*50}")
                logger.info(f"Processing demo: {demo_file.name}")

                result = self.process_demo(str(demo_file))
                account_mapping[demo_file.stem] = result["account_id"]

                results["processed"].append({
                    "file": str(demo_file),
                    "type": "demo",
                    "result": result
                })
                results["summary"]["successful"] += 1

            except Exception as e:
                logger.error(f"Error processing {demo_file}: {e}")
                results["errors"].append({
                    "file": str(demo_file),
                    "type": "demo",
                    "error": str(e)
                })
                results["summary"]["failed"] += 1

        # Find onboarding files
        onboarding_files = list(onboarding_dir.glob("*.txt")) + list(onboarding_dir.glob("*.md"))
        results["summary"]["total_onboardings"] = len(onboarding_files)

        logger.info(f"\nFound {len(onboarding_files)} onboarding transcripts")

        # Process onboardings
        for onboarding_file in onboarding_files:
            try:
                # Find matching account
                account_id = None

                # Check explicit mapping first
                if mapping and onboarding_file.stem in mapping:
                    account_id = mapping[onboarding_file.stem]
                else:
                    # Try to match by filename similarity
                    for demo_stem, acc_id in account_mapping.items():
                        # Check if onboarding file contains the demo file stem
                        if demo_stem in onboarding_file.stem or onboarding_file.stem in demo_stem:
                            account_id = acc_id
                            break

                        # Check for common naming patterns
                        demo_clean = demo_stem.replace("demo_", "").replace("_demo", "")
                        onboard_clean = onboarding_file.stem.replace("onboarding_", "").replace("_onboarding", "")
                        if demo_clean == onboard_clean:
                            account_id = acc_id
                            break

                if not account_id:
                    # Use first account as fallback or skip
                    available = self.file_store.list_accounts()
                    if available:
                        # Try to find unprocessed account
                        for acc in available:
                            if not self.file_store.account_exists(acc, "v2"):
                                account_id = acc
                                break
                        if not account_id:
                            logger.warning(f"No matching account for {onboarding_file}, skipping")
                            continue
                    else:
                        logger.warning(f"No accounts available for {onboarding_file}, skipping")
                        continue

                logger.info(f"\n{'='*50}")
                logger.info(f"Processing onboarding: {onboarding_file.name}")
                logger.info(f"Matched to account: {account_id}")

                result = self.process_onboarding(str(onboarding_file), account_id)

                results["processed"].append({
                    "file": str(onboarding_file),
                    "type": "onboarding",
                    "account_id": account_id,
                    "result": result
                })
                results["summary"]["successful"] += 1

            except Exception as e:
                logger.error(f"Error processing {onboarding_file}: {e}")
                results["errors"].append({
                    "file": str(onboarding_file),
                    "type": "onboarding",
                    "error": str(e)
                })
                results["summary"]["failed"] += 1

        # Final summary
        if results["errors"]:
            results["success"] = False

        return results


# CLI Commands
@click.group()
@click.option('--output-dir', '-o', default='outputs/accounts', help='Output directory')
@click.option('--template-dir', '-t', default='templates', help='Template directory')
@click.option('--no-llm', is_flag=True, help='Disable LLM extraction (rule-based only)')
@click.option('--verbose', '-v', is_flag=True, help='Verbose output')
@click.pass_context
def cli(ctx, output_dir, template_dir, no_llm, verbose):
    """Clara AI - Zero-Cost Automation Pipeline"""
    ctx.ensure_object(dict)

    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    ctx.obj['processor'] = ClaraProcessor(
        output_dir=output_dir,
        template_dir=template_dir,
        llm_enabled=not no_llm
    )


@cli.command()
@click.argument('transcript', type=click.Path(exists=True))
@click.option('--account-id', '-a', help='Override account ID')
@click.pass_context
def process_demo(ctx, transcript, account_id):
    """Process a demo call transcript to generate v1 configuration."""
    processor = ctx.obj['processor']

    try:
        result = processor.process_demo(transcript, account_id)
        click.echo("\n" + "="*50)
        click.echo("Demo Processing Complete!")
        click.echo("="*50)
        click.echo(f"Account ID: {result['account_id']}")
        click.echo(f"Version: {result['version']}")
        click.echo(f"Extraction Method: {result['extraction_method']}")
        click.echo("\nOutput Files:")
        for name, path in result['output_files'].items():
            click.echo(f"  - {name}: {path}")

        if result['questions_or_unknowns']:
            click.echo("\nQuestions/Unknowns:")
            for q in result['questions_or_unknowns']:
                click.echo(f"  - {q}")

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument('transcript', type=click.Path(exists=True))
@click.argument('account_id')
@click.pass_context
def process_onboarding(ctx, transcript, account_id):
    """Process an onboarding call transcript to generate v2 configuration."""
    processor = ctx.obj['processor']

    try:
        result = processor.process_onboarding(transcript, account_id)
        click.echo("\n" + "="*50)
        click.echo("Onboarding Processing Complete!")
        click.echo("="*50)
        click.echo(f"Account ID: {result['account_id']}")
        click.echo(f"Version: {result['version']}")
        click.echo(f"Changes Applied: {result['changes_count']}")
        click.echo("\nOutput Files:")
        for name, path in result['output_files'].items():
            click.echo(f"  - {name}: {path}")

        if result['questions_resolved']:
            click.echo("\nQuestions Resolved:")
            for q in result['questions_resolved']:
                click.echo(f"  - {q}")

        if result['new_questions']:
            click.echo("\nRemaining Questions:")
            for q in result['new_questions']:
                click.echo(f"  - {q}")

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument('demo_dir', type=click.Path(exists=True))
@click.argument('onboarding_dir', type=click.Path(exists=True))
@click.option('--mapping', '-m', type=click.Path(exists=True), help='JSON file mapping demo to onboarding files')
@click.pass_context
def batch_process(ctx, demo_dir, onboarding_dir, mapping):
    """Process all demo and onboarding transcripts in batch."""
    processor = ctx.obj['processor']

    # Load mapping if provided
    mapping_dict = None
    if mapping:
        with open(mapping, 'r') as f:
            mapping_dict = json.load(f)

    try:
        result = processor.batch_process(demo_dir, onboarding_dir, mapping_dict)

        click.echo("\n" + "="*50)
        click.echo("Batch Processing Complete!")
        click.echo("="*50)
        click.echo(f"Total Demos: {result['summary']['total_demos']}")
        click.echo(f"Total Onboardings: {result['summary']['total_onboardings']}")
        click.echo(f"Successful: {result['summary']['successful']}")
        click.echo(f"Failed: {result['summary']['failed']}")

        if result['errors']:
            click.echo("\nErrors:")
            for error in result['errors']:
                click.echo(f"  - {error['file']}: {error['error']}")

        if not result['success']:
            sys.exit(1)

    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def list_accounts(ctx):
    """List all processed accounts."""
    processor = ctx.obj['processor']

    accounts = processor.file_store.list_accounts()
    if not accounts:
        click.echo("No accounts found.")
        return

    click.echo("\nProcessed Accounts:")
    click.echo("="*50)
    for account in accounts:
        versions = processor.file_store.list_versions(account)
        click.echo(f"  {account}: versions {', '.join(versions)}")


@cli.command()
@click.argument('account_id')
@click.option('--version', '-v', default='v1', help='Version to show')
@click.pass_context
def show_account(ctx, account_id, version):
    """Show account details."""
    processor = ctx.obj['processor']

    memo = processor.file_store.load_account_memo(account_id, version)
    if not memo:
        click.echo(f"Account not found: {account_id} ({version})")
        return

    click.echo(f"\nAccount: {account_id} ({version})")
    click.echo("="*50)
    click.echo(json.dumps(memo, indent=2))


if __name__ == '__main__':
    cli(obj={})
