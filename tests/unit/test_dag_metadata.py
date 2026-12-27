import json
import subprocess
import sys

from showyourwork import paths


def test_dag_includes_user_script_directives(tmp_path):
    """A script dependency does not need a redundant input declaration."""
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    (tmp_path / "src/scripts").mkdir(parents=True)
    (tmp_path / "src/data").mkdir()
    (tmp_path / "rules").mkdir()
    for name in ("implicit", "explicit"):
        (tmp_path / f"src/scripts/{name}.py").write_text(
            "from pathlib import Path\n"
            "Path(snakemake.output[0]).write_text('synthetic observations')\n"
        )

    (tmp_path / "rules/sample.smk").write_text(
        """
rule implicit:
    output:
        "src/data/{sample}.txt",
    params:
        scripts="../src/scripts",
    script:
        "{params.scripts}/{wildcards.sample}.py"
"""
    )
    dag_rules = (paths.showyourwork().rules / "dag.smk").as_posix()
    (tmp_path / "Snakefile").write_text(
        f"""
import json
from pathlib import Path

import snakemake
from showyourwork.patches import get_snakemake_variable

config["user_abspath"] = str(Path.cwd())


def capture_metadata(wildcards):
    snakemake.workflow.checkpoints.syw__dag.get()
    add_dag_metadata_to_config(get_snakemake_variable("dag"))
    return []


rule graph:
    input:
        "src/data/implicit.txt",
        "src/data/explicit.txt",
        capture_metadata,
    output:
        "dependencies.json",
    run:
        dependencies = config["dag_dependencies"]
        Path(output[0]).write_text(json.dumps(dependencies))


rule explicit:
    input:
        "src/scripts/explicit.py",
    output:
        "src/data/explicit.txt",
    script:
        "src/scripts/explicit.py"


include: "rules/sample.smk"
include: {dag_rules!r}
"""
    )

    subprocess.run(
        [
            sys.executable,
            "-m",
            "snakemake",
            "--cores",
            "1",
            "--shared-fs-usage",
            "none",
            "--force-use-threads",
        ],
        cwd=tmp_path,
        check=True,
    )
    result = json.loads((tmp_path / "dependencies.json").read_text())
    assert result["src/data/implicit.txt"] == ["src/scripts/implicit.py"]
    assert result["src/data/explicit.txt"] == ["src/scripts/explicit.py"]
