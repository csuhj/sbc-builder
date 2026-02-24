from __future__ import annotations
import json
import re
from pathlib import Path

import pandas as pd

from src.models import Player, SBCDefinition

_DATA_PATH = Path(__file__).parent.parent / 'data' / 'all_players.csv'
_SBCS_DIR = Path(__file__).parent.parent / 'sbcs'

_players: list[Player] | None = None


def get_players() -> list[Player]:
    global _players
    if _players is None:
        _players = _load_players()
    return _players


def _load_players() -> list[Player]:
    df = pd.read_csv(_DATA_PATH, dtype=str)
    df = df.rename(columns={'Alternative positions': 'alt_positions'})
    df['alt_positions'] = df['alt_positions'].fillna('')
    players = []
    for i, row in enumerate(df.itertuples(index=False)):
        alt_raw = getattr(row, 'alt_positions', '') or ''
        alt_positions = [p.strip() for p in alt_raw.split(',') if p.strip()]

        players.append(Player(
            id=i,
            name=str(row.Name),
            ovr=int(row.OVR),
            position=str(row.Position).strip(),
            alt_positions=alt_positions,
            nation=str(row.Nation).strip(),
            league=str(row.League).strip(),
            team=str(row.Team).strip(),
            age=int(row.Age),
            gender=str(row.Gender).strip(),
        ))
    return players


def _sbc_filename(name: str) -> Path:
    safe = re.sub(r'[^\w\s-]', '', name).strip().lower()
    safe = re.sub(r'\s+', '_', safe)
    return _SBCS_DIR / f"{safe}.json"


def save_sbc(sbc: SBCDefinition) -> Path:
    _SBCS_DIR.mkdir(exist_ok=True)
    path = _sbc_filename(sbc.name)
    path.write_text(json.dumps(sbc.to_dict(), indent=2))
    return path


def load_sbc(name: str) -> SBCDefinition:
    path = _sbc_filename(name)
    data = json.loads(path.read_text())
    return SBCDefinition.from_dict(data)


def delete_sbc(name: str) -> None:
    _sbc_filename(name).unlink(missing_ok=True)


def list_saved_sbcs() -> list[str]:
    _SBCS_DIR.mkdir(exist_ok=True)
    return sorted(p.stem for p in _SBCS_DIR.glob('*.json'))
