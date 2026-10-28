"""Servidor MCP de cfdi-mcp: consultar_catalogo y listar_catalogos (buscar y leer_fragmento llegan en T-3).

Uso: uv run python -m cfdi_mcp.servidor [--stdio] [--db cfdi.db] [--puerto 8000]
"""
import argparse
from contextlib import closing
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from cfdi_mcp import catalogos, db


def crear(ruta_db) -> MCPServer:
    mcp = MCPServer("cfdi-mcp")

    @mcp.tool()
    def consultar_catalogo(catalogo: str, clave: str | None = None, texto: str | None = None) -> catalogos.Consulta:
        """Consulta un catálogo oficial del SAT para el CFDI 4.0 (p. ej. c_UsoCFDI, c_FormaPago, c_RegimenFiscal).

        - Con `clave`: la entrada exacta de esa clave (p. ej. catalogo="c_UsoCFDI", clave="G03").
        - Con `texto`: las entradas cuya clave o descripción contienen el texto (sin distinguir acentos ni mayúsculas).
        - Sin `clave` ni `texto`: todas las entradas.
        Devuelve como máximo 50 entradas y el total. c_TasaOCuota no tiene clave propia: se consulta por el valor como
        va en el XML (clave="0.160000") y devuelve las filas con ese valor fijo y los rangos que lo contienen.
        """
        # Conexión por llamada: las herramientas síncronas corren en un hilo distinto al que abrió la base.
        with closing(db.conectar(ruta_db)) as con:
            try:
                return catalogos.consultar(con, catalogo, clave, texto)
            except LookupError as e:
                raise ToolError(str(e)) from e

    @mcp.tool()
    def listar_catalogos() -> list[catalogos.Catalogo]:
        """Lista los catálogos del SAT cargados, con su versión, vigencia y número de entradas."""
        with closing(db.conectar(ruta_db)) as con:
            return catalogos.listar(con)

    return mcp


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stdio", action="store_true", help="usar stdio en lugar de Streamable HTTP")
    ap.add_argument("--db", default="cfdi.db")
    ap.add_argument("--puerto", type=int, default=8000)
    args = ap.parse_args()
    if not Path(args.db).exists():  # sqlite3.connect crearía una base vacía
        ap.error(f"no existe {args.db}; constrúyela con: uv run --env-file .env python -m cfdi_mcp.ingesta")
    servidor = crear(args.db)
    if args.stdio:
        servidor.run("stdio")
    else:
        servidor.run("streamable-http", port=args.puerto)


if __name__ == "__main__":
    main()
