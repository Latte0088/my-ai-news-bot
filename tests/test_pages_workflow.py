"""pages.yml の構造テスト（GitHub Pages デプロイの自動リトライを守る）。

PR #29 で追加した「デプロイ失敗時に1回だけ自動で再試行する」仕組みが、
ワークフロー定義の書き換えで失われていないことを検証する。
実際のデプロイ成否はテストできないため、ここでは定義の構造だけを見る。
"""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
PAGES_YML = REPO_ROOT / ".github" / "workflows" / "pages.yml"


def _deploy_steps():
    workflow = yaml.safe_load(PAGES_YML.read_text(encoding="utf-8"))
    return workflow["jobs"]["deploy"]["steps"]


def _step_by_id(steps, step_id):
    for step in steps:
        if step.get("id") == step_id:
            return step
    return None


def test_deployment_step_continues_on_error():
    """初回デプロイは失敗してもジョブを落とさず、リトライに回す。"""
    steps = _deploy_steps()
    deployment = _step_by_id(steps, "deployment")
    assert deployment is not None, "id: deployment のステップが無い"
    assert deployment.get("uses", "").startswith("actions/deploy-pages@")
    assert deployment.get("continue-on-error") is True


def test_wait_step_runs_only_after_deployment_failure():
    """リトライ前の待機ステップは、初回デプロイ失敗時にだけ走る。"""
    steps = _deploy_steps()
    deployment_idx = next(
        i for i, s in enumerate(steps) if s.get("id") == "deployment"
    )
    retry_idx = next(
        i for i, s in enumerate(steps) if s.get("id") == "deployment_retry"
    )
    waits = [
        (i, s)
        for i, s in enumerate(steps)
        if "sleep" in str(s.get("run", ""))
        and "steps.deployment.outcome" in str(s.get("if", ""))
    ]
    assert waits, "初回失敗時に待機するステップが無い"
    wait_idx = waits[0][0]
    assert deployment_idx < wait_idx < retry_idx


def test_retry_step_conditions_on_first_failure():
    """再試行ステップは初回デプロイの失敗を条件に実行される。"""
    steps = _deploy_steps()
    retry = _step_by_id(steps, "deployment_retry")
    assert retry is not None, "id: deployment_retry のステップが無い"
    condition = str(retry.get("if", ""))
    assert "steps.deployment.outcome" in condition
    assert "failure" in condition


def test_retry_redeploys_without_reuploading():
    """再試行はデプロイだけをやり直し、アーティファクトを再アップロードしない。

    upload を再実行するとアーティファクトが重複して必ず失敗するため、
    リトライは deploy-pages の再実行にとどめる必要がある。
    """
    steps = _deploy_steps()
    retry = _step_by_id(steps, "deployment_retry")
    assert retry is not None
    assert retry.get("uses", "").startswith("actions/deploy-pages@")
    uploads = [
        s for s in steps if "upload-pages-artifact" in str(s.get("uses", ""))
    ]
    assert len(uploads) == 1, "アップロードステップは1つだけのはず"


def test_final_gate_fails_when_both_attempts_fail():
    """初回・再試行の両方が失敗したら、ジョブを失敗として終わらせる。"""
    steps = _deploy_steps()
    retry_idx = next(
        i for i, s in enumerate(steps) if s.get("id") == "deployment_retry"
    )
    gates = [
        s
        for i, s in enumerate(steps)
        if i > retry_idx
        and "steps.deployment.outcome" in str(s.get("if", ""))
        and "steps.deployment_retry.outcome" in str(s.get("if", ""))
        and "exit 1" in str(s.get("run", ""))
    ]
    assert gates, "両方失敗したときにジョブを失敗させる判定ステップが無い"
