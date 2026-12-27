"""Servidor MCP de cfdi-mcp: buscar, leer_fragmento, consultar_catalogo y listar_catalogos.

Uso: uv run --env-file .env python -m cfdi_mcp.servidor [--stdio] [--db cfdi.db] [--puerto 8000]
"""
import argparse
from contextlib import closing
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from cfdi_mcp import busqueda, catalogos, db
from cfdi_mcp.embeddings import Embeddings, OpenAIEmbeddings
from cfdi_mcp.fragmento import Fragmento


def crear(ruta_db, emb: Embeddings) -> MCPServer:
    mcp = MCPServer("cfdi-mcp")

    @mcp.tool()
    def buscar(consulta: str, n: int = busqueda.POR_OMISION) -> list[Fragmento]:
        """Busca en la documentación oficial del SAT para el CFDI 4.0: Anexo 20 sección I (guía de llenado, un
        fragmento por campo y por nodo) y apéndices 1, 2, 3, 5 y 6 (notas generales, tipos de CFDI, clasificación de
        productos y servicios, CFDI de egresos y anticipos), preguntas frecuentes del Anexo 20 y matriz de errores CFDI
        4.0 (uno por código); y la guía de llenado del complemento de Pagos 2.0 (comprobante tipo P y complemento, un
        fragmento por campo y por nodo, más su introducción) con su matriz de errores (códigos CRP, uno por código); y
        la guía de llenado del recibo de nómina, complemento de Nómina 1.2 (comprobante tipo N y complemento, un
        fragmento por campo y por nodo, más su introducción) y sus apéndices 1, 3 y 6 (notas generales, preguntas y
        respuestas, y claves de percepciones, deducciones y otros pagos por régimen; sin los demás apéndices ni su matriz
        de errores). Los catálogos propios de nómina (c_TipoPercepcion, c_TipoDeduccion, c_TipoOtroPago…) no están en
        consultar_catalogo: de ellos solo hay las claves que muestra la guía.

        Combina búsqueda por palabras (claves y códigos exactos como CFDI40147; sin distinguir acentos) y por
        significado (preguntas coloquiales). Devuelve los `n` fragmentos más relevantes (de 1 a 20; 8 por omisión),
        cada uno con id, documento, sección para citar, tipo y texto completo. Cita cada fragmento por su `id`.
        """
        with closing(db.conectar(ruta_db)) as con:
            try:
                return busqueda.buscar(con, emb, consulta, n)
            except ValueError as e:
                raise ToolError(str(e)) from e

    @mcp.tool()
    def leer_fragmento(id: str) -> Fragmento:
        """Devuelve un fragmento completo por su id (p. ej. "anexo20:I/Receptor/UsoCFDI", "faq:12",
        "matriz:CFDI40147", "pagos20:II/Pago/FechaPago", "nomina12:II/Nomina/FechaPago"), con documento, sección
        para citar, tipo y texto. Los ids salen de `buscar`."""
        with closing(db.conectar(ruta_db)) as con:
            try:
                return busqueda.leer(con, id)
            except LookupError as e:
                raise ToolError(str(e)) from e

    @mcp.tool()
    def consultar_catalogo(catalogo: str, clave: str | None = None, texto: str | None = None) -> catalogos.Consulta:
        """Consulta un catálogo oficial del SAT para el CFDI 4.0. Hay 25 (listar_catalogos los da con su versión): los
        del comprobante (c_UsoCFDI, c_RegimenFiscal, c_FormaPago, c_MetodoPago, c_TipoDeComprobante, c_TipoRelacion,
        c_ObjetoImp, c_Impuesto, c_TipoFactor, c_TasaOCuota, c_Exportacion, c_Moneda, c_Periodicidad, c_Meses, c_Pais,
        c_ClaveUnidad), c_ClaveProdServ, c_CodigoPostal, c_Estado, c_Municipio, c_Localidad, c_Colonia, c_Aduana,
        c_PatenteAduanal y c_NumPedimentoAduana.

        - Con `clave`: las entradas con esa clave exacta (p. ej. catalogo="c_UsoCFDI", clave="G03").
        - Con `texto`: las entradas cuya clave, descripción o atributos contienen el texto, sin distinguir acentos ni
          mayúsculas (p. ej. texto="consultoría" en c_ClaveProdServ también busca en sus palabras similares).
        - Con los dos, ambas condiciones; sin ninguno, todas las entradas.
        Devuelve como máximo 50 entradas y el total.

        Reglas especiales:
        - c_TasaOCuota no tiene clave propia: se consulta por el valor como va en el XML (clave="0.160000") y devuelve
          las filas con ese valor fijo y los rangos que lo contienen.
        - c_Colonia, c_Municipio y c_Localidad repiten la clave (es única con el código postal o con el estado): una
          clave devuelve todas sus filas; acota con texto (p. ej. c_Colonia clave="0001" texto="01000"; c_Municipio
          clave="010" texto="CMX").
        - c_NumPedimentoAduana: clave = número de pedimento como va en el XML (p. ej. "10  47  3807  8003832") o
          "<ejercicio>-<aduana>-<patente>" (p. ej. "2010-47-3807"); devuelve la fila de ese año, aduana y patente si el
          progresivo cabe en su cantidad.
        - c_CodigoPostal, c_PatenteAduanal y c_NumPedimentoAduana no traen descripción: sus datos van en atributos
          (p. ej. c_estado y c_municipio de un código postal).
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
    with closing(db.conectar(args.db)) as con:
        emb = OpenAIEmbeddings(modelo=db.modelo(con))  # consultar con el mismo modelo con el que se indexó
    servidor = crear(args.db, emb)
    if args.stdio:
        servidor.run("stdio")
    else:
        servidor.run("streamable-http", port=args.puerto)


if __name__ == "__main__":
    main()
