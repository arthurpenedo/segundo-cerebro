import pytest

from cerebro import dia


@pytest.fixture(autouse=True)
def _sem_crm_real(tmp_path_factory, monkeypatch):
    """Nenhum teste lê o CRM de verdade do Arthur."""
    monkeypatch.setattr(dia, "CRM_PADRAO", tmp_path_factory.mktemp("crm") / "nao-existe.db")
