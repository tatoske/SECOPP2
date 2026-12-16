from datetime import datetime
from typing import Optional
import httpx
from app.core.config import settings
from app.domain.entities import SecopProcessDTO
from app.domain.ports import SecopClientPort

# Dataset oficial de Procesos de Compra SECOP II en Datos Abiertos Colombia (Socrata)
SECOP_II_DATASET_URL = "https://www.datos.gov.co/resource/p6dx-8zbt.json"


class SocrataSecopClient(SecopClientPort):
    """Consulta procesos públicos de SECOP II usando la API Socrata de datos.gov.co."""

    async def search_processes(
        self,
        keywords: list[str],
        unspsc_codes: list[str],
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        limit: int = 25,
    ) -> list[SecopProcessDTO]:
        today_iso = datetime.utcnow().strftime("%Y-%m-%dT00:00:00")
        where_clauses = [
            "estado_del_procedimiento != 'Cancelado'",
            f"((estado_del_procedimiento = 'Publicado' AND fecha_de_recepcion_de >= '{today_iso}') OR estado_del_procedimiento = 'Borrador')",
        ]

        if keywords:
            kw_filters = [f"upper(descripci_n_del_procedimiento) like upper('%{kw.strip()}%')" for kw in keywords if kw.strip()]
            if kw_filters:
                where_clauses.append(f"({' OR '.join(kw_filters)})")

        if unspsc_codes:
            code_filters = [f"codigo_principal_de_categoria like '%{code.strip()}%'" for code in unspsc_codes if code.strip()]
            if code_filters:
                where_clauses.append(f"({' OR '.join(code_filters)})")

        if min_value is not None:
            where_clauses.append(f"precio_base >= {min_value}")
        if max_value is not None:
            where_clauses.append(f"precio_base <= {max_value}")

        params = {
            "$where": " AND ".join(where_clauses),
            "$order": "fecha_de_publicacion_del DESC",
            "$limit": limit,
        }
        headers = {}
        if settings.socrata_app_token:
            headers["X-App-Token"] = settings.socrata_app_token

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(SECOP_II_DATASET_URL, params=params, headers=headers)
            resp.raise_for_status()
            rows = resp.json()

        results: list[SecopProcessDTO] = []
        for row in rows:
            pid = row.get("id_del_proceso") or row.get("referencia_del_proceso") or "N/A"
            results.append(
                SecopProcessDTO(
                    process_id=pid,
                    entity_name=row.get("entidad", "Entidad no especificada"),
                    object_description=row.get("descripci_n_del_procedimiento", ""),
                    modality=row.get("modalidad_de_contratacion", ""),
                    estimated_value=float(row.get("precio_base") or 0),
                    publication_date=self._parse_dt(row.get("fecha_de_publicacion_del")),
                    closing_date=self._parse_dt(row.get("fecha_de_recepcion_de")),
                    unspsc_code=row.get("codigo_principal_de_categoria"),
                    process_url=row.get("urlproceso", {}).get("url", "") if isinstance(row.get("urlproceso"), dict) else str(row.get("urlproceso") or ""),
                    status=row.get("estado_del_procedimiento", ""),
                )
            )
        return results

    def _parse_dt(self, raw: Optional[str]) -> Optional[datetime]:
        if not raw:
            return None
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None

    async def get_process_by_id(self, process_id: str) -> Optional[SecopProcessDTO]:
        params = {"$where": f"id_del_proceso = '{process_id}' OR referencia_del_proceso = '{process_id}'", "$limit": 1}
        headers = {"X-App-Token": settings.socrata_app_token} if settings.socrata_app_token else {}
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(SECOP_II_DATASET_URL, params=params, headers=headers)
            resp.raise_for_status()
            rows = resp.json()
        if not rows:
            return None
        row = rows[0]
        return SecopProcessDTO(
            process_id=row.get("id_del_proceso") or row.get("referencia_del_proceso") or process_id,
            entity_name=row.get("entidad", "Entidad no especificada"),
            object_description=row.get("descripci_n_del_procedimiento", ""),
            modality=row.get("modalidad_de_contratacion", ""),
            estimated_value=float(row.get("precio_base") or 0),
            publication_date=self._parse_dt(row.get("fecha_de_publicacion_del")),
            closing_date=self._parse_dt(row.get("fecha_de_recepcion_de")),
            unspsc_code=row.get("codigo_principal_de_categoria"),
            process_url=row.get("urlproceso", {}).get("url", "") if isinstance(row.get("urlproceso"), dict) else str(row.get("urlproceso") or ""),
            status=row.get("estado_del_procedimiento", ""),
        )
