"""
Lecture des fichiers Excel exportés par l'application PDA (Strategy par format).

Trois formats d'export existent selon la version de l'application :

- « comptage » (feuille « Comptage N » + feuille « Infos », fichier JOB-xxxx_CN_date.xlsx) :
    Job, Comptage, Emplacement, Code-barres, Code interne, Désignation, Quantité, N° lot,
    DLC, N° série, Date comptage, Synchronisé, Erreur de synchronisation, Référence ligne
  -> emplacement par référence, article par code interne (ou code-barres).

- « entries » (feuille « JOB-xxxx entries ») :
    #, Location, Article, Barcode, Quantity, Count date, Status
  -> emplacement par référence, article par code produit (ou code-barres).

- « données » (feuille « Données », fichier JOB-xxxx_N_counting.xlsx) :
    Référence Job, Ordre Counting, Référence Détail, Quantité Inventoriée,
    Référence Produit, Emplacement, DLC, N° Lot, ...
  -> emplacement et article par identifiant serveur.

Chaque stratégie renvoie des lignes normalisées (ParsedRow) ; la résolution en objets
serveur et l'enregistrement sont faits par le service.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


def _norm(value: Any) -> str:
    return str(value or '').strip().lower()


def _clean(value: Any) -> Optional[str]:
    text = str(value).strip() if value is not None else ''
    return None if text == '' or text.upper() == 'N/A' else text


@dataclass
class ParsedRow:
    row_number: int
    quantity: Any
    location_reference: Optional[str] = None
    location_id: Optional[int] = None
    product_code: Optional[str] = None
    barcode: Optional[str] = None
    product_id: Optional[int] = None
    dlc: Any = None  # date Excel ou texte
    n_lot: Optional[str] = None
    job_reference: Optional[str] = None
    counting_order: Optional[int] = None


@dataclass
class ParsedFile:
    format_key: str
    rows: List[ParsedRow] = field(default_factory=list)


class PdaExportFormatStrategy(ABC):

    @abstractmethod
    def format_key(self) -> str:
        """Identifiant du format."""

    @abstractmethod
    def matches(self, headers: List[str]) -> bool:
        """True si les en-têtes (normalisés) correspondent à ce format."""

    @abstractmethod
    def parse_row(self, row_number: int, values: Dict[str, Any]) -> Optional[ParsedRow]:
        """Ligne normalisée, ou None pour une ligne vide."""


class EntriesFormatStrategy(PdaExportFormatStrategy):

    def format_key(self):
        return 'entries'

    def matches(self, headers):
        return 'location' in headers and 'quantity' in headers

    def parse_row(self, row_number, values):
        location = _clean(values.get('location'))
        quantity = values.get('quantity')
        if location is None and _clean(quantity) is None:
            return None
        return ParsedRow(
            row_number=row_number,
            quantity=quantity,
            location_reference=location,
            product_code=_clean(values.get('article')),
            barcode=_clean(values.get('barcode')),
        )


class ComptageFormatStrategy(PdaExportFormatStrategy):
    """Export actuel de l'application (feuille « Comptage N »)."""

    def format_key(self):
        return 'comptage'

    def matches(self, headers):
        return 'emplacement' in headers and 'quantité' in headers and 'code interne' in headers

    def parse_row(self, row_number, values):
        location = _clean(values.get('emplacement'))
        quantity = values.get('quantité')
        if location is None and _clean(quantity) is None:
            return None
        order = DonneesFormatStrategy._as_id(values.get('comptage'))
        dlc = values.get('dlc')
        return ParsedRow(
            row_number=row_number,
            quantity=quantity,
            location_reference=location,
            product_code=_clean(values.get('code interne')),
            barcode=_clean(values.get('code-barres')),
            dlc=dlc if not isinstance(dlc, str) else _clean(dlc),
            n_lot=_clean(values.get('n° lot')),
            job_reference=_clean(values.get('job')),
            counting_order=order,
        )


class DonneesFormatStrategy(PdaExportFormatStrategy):

    def format_key(self):
        return 'donnees'

    def matches(self, headers):
        return 'emplacement' in headers and 'quantité inventoriée' in headers

    @staticmethod
    def _as_id(value):
        text = _clean(value)
        if text is None:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None

    def parse_row(self, row_number, values):
        location_raw = _clean(values.get('emplacement'))
        quantity = values.get('quantité inventoriée')
        if location_raw is None and _clean(quantity) is None:
            return None
        location_id = self._as_id(location_raw)
        order = self._as_id(values.get('ordre counting'))
        return ParsedRow(
            row_number=row_number,
            quantity=quantity,
            location_id=location_id,
            # Une référence non numérique est traitée comme une référence d'emplacement
            location_reference=None if location_id is not None else location_raw,
            product_id=self._as_id(values.get('référence produit')),
            dlc=_clean(values.get('dlc')),
            n_lot=_clean(values.get('n° lot')),
            job_reference=_clean(values.get('référence job')),
            counting_order=order,
        )


class PdaExportFormatDispatcher:
    """Choisit la stratégie d'après les en-têtes de la première ligne."""

    def __init__(self):
        self.strategies: List[PdaExportFormatStrategy] = [
            ComptageFormatStrategy(), EntriesFormatStrategy(), DonneesFormatStrategy(),
        ]

    def parse(self, header_row: List[Any], data_rows: List[List[Any]]) -> ParsedFile:
        headers = [_norm(h) for h in header_row]
        strategy = next((s for s in self.strategies if s.matches(headers)), None)
        if strategy is None:
            raise ValueError(
                "Format de fichier non reconnu. Colonnes attendues : "
                "« Job, Comptage, Emplacement, Code interne, Quantité », "
                "« Location, Article, Barcode, Quantity » ou "
                "« Emplacement, Référence Produit, Quantité Inventoriée »."
            )
        parsed = ParsedFile(format_key=strategy.format_key())
        for index, raw in enumerate(data_rows, start=2):  # ligne 1 = en-têtes
            values = {headers[i]: raw[i] for i in range(min(len(headers), len(raw))) if headers[i]}
            row = strategy.parse_row(index, values)
            if row is not None:
                parsed.rows.append(row)
        return parsed
