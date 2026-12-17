import streamlit as st
import pyodbc
import pandas as pd

st.set_page_config(page_title="Pedidos Pendientes", layout="wide")
st.title("Reporte de Pedidos Pendientes por Surtir y Facturar")

@st.cache_data(ttl=600)
def cargar_pedidos():
    # Si lo corres en tu PC con Windows, usa la línea del DSN:
    #cadena_conexion = "DSN=CUBO;UID=u101;PWD=vj3ifdklq"
    
    # Si lo subes a Streamlit Cloud, descomenta las siguientes líneas y comenta la de arriba:
     cadena_conexion = (
         f"DRIVER={st.secrets['DB_DRIVER']};"
         f"SERVER={st.secrets['DB_SERVER']};"
         f"PORT={st.secrets['DB_PORT']};"
         f"DATABASE={st.secrets['DB_NAME']};"
         f"UID={st.secrets['DB_USER']};"
         f"PWD={st.secrets['DB_PASS']};"
     )

    conexion = pyodbc.connect(cadena_conexion)
    
    consulta = """
        SELECT 
            fpenc.pefecha AS FECHA,
            fpenc.pevence AS FECHA_VENCE,
            fcli.clicod AS CODIGO_CLIENTE,
            fcli.clinom AS CLIENTE,
            icod AS CODIGO,
            MID(ICOD,1,6) AS MODELO,
            ICOLOR,
            MID(ICOD,11,13) AS TALLA,
            PEDATE3 AS FECHA_ASIGNADO,
            PLPRECI AS PRECIO_UNITARIO,
            (plcant - plsurt) AS PENDIENTE_FACTURA,
            plsurt AS SURTIDO,
            plcant AS PEDIDO,
            PLASIGNADO AS ASIGNADO,
            (plcant - plsurt - PLASIGNADO) AS PENDIENTE_SURTIR,
            DATE_FORMAT(pevence,'%Y/%m') AS MES_VENCE
        FROM fplin
        LEFT JOIN fpenc ON fpenc.peseq = fplin.peseq
        LEFT JOIN fcli ON fcli.cliseq = fplin.cliseq
        LEFT JOIN finv ON finv.iseq = fplin.iseq
        WHERE PLTIPMV IN ('P') 
          AND (plcant - plsurt) > 0 
          AND penum <> '' 
          AND pespedido = 1 
          AND fcli.clicod LIKE 'C%'
    """
    
    df = pd.read_sql(consulta, conexion)
    conexion.close()
    return df

if st.button("Actualizar datos"):
    st.cache_data.clear()

try:
    with st.spinner("Consultando pedidos en CUBO..."):
        df = cargar_pedidos()

    # --- FILTROS INTERACTIVOS ---
    col1, col2, col3 = st.columns(3)
    
    with col1:
        busqueda_cliente = st.text_input("Buscar Cliente (Código o Nombre):")
    with col2:
        busqueda_modelo = st.text_input("Buscar Modelo o Código:")
    with col3:
        meses = ["Todos"] + sorted(df["MES_VENCE"].dropna().astype(str).unique().tolist())
        mes_seleccionado = st.selectbox("Mes de Vencimiento:", meses)

    df_filtrado = df.copy()

    if busqueda_cliente:
        df_filtrado = df_filtrado[
            df_filtrado["CODIGO_CLIENTE"].astype(str).str.contains(busqueda_cliente, case=False, na=False) |
            df_filtrado["CLIENTE"].astype(str).str.contains(busqueda_cliente, case=False, na=False)
        ]
    
    if busqueda_modelo:
        df_filtrado = df_filtrado[
            df_filtrado["MODELO"].astype(str).str.contains(busqueda_modelo, case=False, na=False) |
            df_filtrado["CODIGO"].astype(str).str.contains(busqueda_modelo, case=False, na=False)
        ]

    if mes_seleccionado != "Todos":
        df_filtrado = df_filtrado[df_filtrado["MES_VENCE"].astype(str) == mes_seleccionado]

    # --- INDICADORES (KPIs) ---
    st.divider()
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    kpi1.metric("Total Pedido", f"{df_filtrado['PEDIDO'].sum():,.0f}")
    kpi2.metric("Surtido", f"{df_filtrado['SURTIDO'].sum():,.0f}")
    kpi3.metric("Asignado", f"{df_filtrado['ASIGNADO'].sum():,.0f}")
    kpi4.metric("Pendiente por Surtir", f"{df_filtrado['PENDIENTE_SURTIR'].sum():,.0f}")
    st.divider()

    # --- TABLA DE DATOS ---
    st.dataframe(df_filtrado, use_container_width=True)

    # --- BOTÓN DE DESCARGA ---
    csv = df_filtrado.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="Descargar reporte filtrado (CSV / Excel)",
        data=csv,
        file_name="pedidos_pendientes.csv",
        mime="text/csv"
    )

except Exception as e:
    st.error(f"Error al ejecutar la consulta: {e}")
