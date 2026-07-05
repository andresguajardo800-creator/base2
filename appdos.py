import streamlit as st
import re

# =====================================================================
# CONFIGURACIÓN DE LA PÁGINA
# =====================================================================
st.set_page_config(
    page_title="OmniSpace Pro - Gestión de Espacios",
    page_icon="🏢",
    layout="wide"
)

# =====================================================================
# 1. CONEXIÓN SEGURA A LA BASE DE DATOS (NUBE / LOCAL VIA SECRETS)
# =====================================================================
# Establece la conexión automática leyendo el archivo .streamlit/secrets.toml
conn = st.connection("postgresql", type="sql")

# =====================================================================
# FUNCIONES AUXILIARES DE LOGICA DE NEGOCIO
# =====================================================================
def limpiar_rut(rut_sucio):
    """Limpia puntos y guiones del RUT y lo convierte a mayúsculas"""
    if not rut_sucio:
        return ""
    rut_limpio = re.sub(r'[^0-9kK]', '', str(rut_sucio))
    return rut_limpio.upper()

# =====================================================================
# INTERFAZ DE USUARIO (STREAMLIT)
# =====================================================================
st.title("🏢 Sistema de Gestión OmniSpace Pro")
st.markdown("---")

# 2.1. Menú Lateral para navegación (st.sidebar)
menu = st.sidebar.selectbox(
    "Seleccione un Módulo",
    ["Dashboard Principal", "Registrar Cliente", "Reservas y Agendamiento", "Mantenimiento Técnico"]
)

# =====================================================================
# MÓDULO 1: DASHBOARD PRINCIPAL (Visualización de datos)
# =====================================================================
if menu == "Dashboard Principal":
    st.header("📊 Panel de Control General")
    
    # Dividir la pantalla en columnas (st.columns)
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Estado de los Espacios")
        # conn.query devuelve directamente un DataFrame listo para usar
        # ttl="1m" mantiene en caché el resultado por 1 minuto para optimizar rendimiento
        df_espacios = conn.query("SELECT id_espacio, nombre, tipo, estado, precio_hora FROM espacio ORDER BY id_espacio;", ttl="1m")
        st.dataframe(df_espacios, use_container_width=True)
        
    with col2:
        st.subheader("Últimas Reservas Registradas")
        df_reservas = conn.query(
            "SELECT id_reserva, id_cliente, id_espacio, fecha_reserva, hora_inicio, hora_fin, monto_total FROM reserva ORDER BY id_reserva DESC LIMIT 5;", 
            ttl="1m"
        )
        st.dataframe(df_reservas, use_container_width=True)

# =====================================================================
# MÓDULO 2: REGISTRAR CLIENTE (Validaciones en Frontend)
# =====================================================================
elif menu == "Registrar Cliente":
    st.header("👤 Registro de Nuevos Clientes")
    
    with st.form("form_cliente", clear_on_submit=True):
        rut_input = st.text_input("RUT (ej: 12.345.678-9)")
        nombre = st.text_input("Nombre Completo")
        correo = st.text_input("Correo Electrónico")
        telefono = st.text_input("Teléfono Móvil (ej: 912345678)")
        
        boton_cliente = st.form_submit_button("Guardar Cliente")
        
        if boton_cliente:
            rut_procesado = limpiar_rut(rut_input)
            
            # Validación estricta del teléfono en Python
            if not telefono.isdigit() or len(telefono) != 9:
                st.error("❌ El teléfono móvil debe contener exactamente 9 dígitos numéricos.")
            elif not rut_procesado or len(nombre) < 3:
                st.error("❌ Por favor, rellene correctamente los campos obligatorios (RUT y Nombre).")
            else:
                # Modificación de datos segura usando conn.session
                with conn.session as session:
                    try:
                        query = """
                            INSERT INTO cliente (rut, nombre, correo, telefono)
                            VALUES (:rut, :nombre, :correo, :telefono);
                        """
                        session.execute(query, {
                            "rut": rut_procesado,
                            "nombre": nombre,
                            "correo": correo,
                            "telefono": telefono
                        })
                        session.commit()
                        st.success(f"🎉 Cliente '{nombre}' registrado con éxito (RUT: {rut_procesado}).")
                    except Exception as e:
                        st.error(f"❌ Error al guardar en la base de datos: {e}")

# =====================================================================
# MÓDULO 3: RESERVAS Y AGENDAMIENTO (Simulación y Triggers)
# =====================================================================
elif menu == "Reservas y Agendamiento":
    st.header("📅 Agendamiento de Espacios")
    
    # Cargar listas para desplegables interactivos
    lista_clientes = conn.query("SELECT id_cliente, nombre FROM cliente;", ttl="5m")
    lista_espacios = conn.query("SELECT id_espacio, nombre, precio_hora FROM espacio WHERE estado = 'Disponible';", ttl="30s")
    
    if lista_clientes.empty or lista_espacios.empty:
        st.warning("⚠️ Asegúrese de tener clientes registrados y espacios disponibles en la base de datos.")
    else:
        with st.form("form_reserva"):
            # Selectores amigables basados en las tablas SQL
            cliente_sel = st.selectbox("Seleccione el Cliente", lista_clientes["nombre"].tolist())
            espacio_sel = st.selectbox("Seleccione el Espacio", lista_espacios["nombre"].tolist())
            
            fecha = st.date_input("Fecha de la Reserva")
            hora_inicio = st.time_input("Hora de Inicio")
            hora_fin = st.time_input("Hora de Término")
            
            # Obtener IDs internos correspondientes a la selección
            id_cliente = int(lista_clientes[lista_clientes["nombre"] == cliente_sel]["id_cliente"].values[0])
            id_espacio = int(lista_spaces = lista_espacios[lista_espacios["nombre"] == espacio_sel]["id_espacio"].values[0])
            
            boton_reserva = st.form_submit_button("Confirmar Agendamiento")
            
            if boton_reserva:
                if hora_inicio >= hora_fin:
                    st.error("❌ La hora de inicio debe ser menor que la hora de término.")
                else:
                    with conn.session as session:
                        try:
                            # Al insertar aquí, tu Trigger 'trg_verificar_estado_espacio' actuará como escudo operativo
                            # Y tu Trigger 'trg_calcular_monto_reserva' calculará el valor automáticamente
                            query = """
                                INSERT INTO reserva (id_cliente, id_espacio, fecha_reserva, hora_inicio, hora_fin)
                                VALUES (:id_cliente, :id_espacio, :fecha, :hora_inicio, :hora_fin);
                            """
                            session.execute(query, {
                                "id_cliente": id_cliente,
                                "id_espacio": id_espacio,
                                "fecha": fecha,
                                "hora_inicio": hora_inicio,
                                "hora_fin": hora_fin
                            })
                            session.commit()
                            st.success("✅ ¡Reserva procesada! Los disparadores automáticos validaron el espacio y calcularon el monto.")
                        except Exception as e:
                            # Captura de excepciones controladas de la base de datos (Ej: RAISE EXCEPTION en Postgres)
                            st.error(f"🛡️ Escudo de Seguridad Operativa: {e}")

# =====================================================================
# MÓDULO 4: MANTENIMIENTO TÉCNICO (Procedimientos Almacenados)
# =====================================================================
elif menu == "Mantenimiento Técnico":
    st.header("🔧 Panel Técnico e Infraestructura")
    st.info("Este módulo permite ejecutar cierres técnicos de emergencia usando los procedimientos almacenados de la base de datos.")
    
    lista_todos_espacios = conn.query("SELECT id_espacio, nombre, estado FROM espacio;", ttl="10s")
    
    if not lista_todos_espacios.empty:
        espacio_maint = st.selectbox("Seleccione espacio para cambiar estado", lista_todos_espacios["nombre"].tolist())
        motivo = st.text_input("Motivo del Mantenimiento / Reporte", "Revisión técnica de infraestructura")
        
        id_espacio_maint = int(lista_todos_espacios[lista_todos_espacios["nombre"] == espacio_maint]["id_espacio"].values[0])
        
        col_btn1, col_btn2 = st.columns(2)
        
        with col_btn1:
            if st.button("🔴 Enviar a Mantenimiento (Llamar Procedimiento SQL)"):
                with conn.session as session:
                    try:
                        # Llamada directa a tu procedimiento almacenado pr_enviar_a_mantenimiento
                        session.execute(
                            "CALL pr_enviar_a_mantenimiento(:id, :motivo);", 
                            {"id": id_espacio_maint, "motivo": motivo}
                        )
                        session.commit()
                        st.success(f"🔧 El espacio '{espacio_maint}' ha sido cerrado por mantenimiento de forma segura.")
                    except Exception as e:
                        st.error(f"❌ No se pudo ejecutar el procedimiento: {e}")
                        
        with col_btn2:
            if st.button("🟢 Rehabilitar Espacio (Volver a Disponible)"):
                with conn.session as session:
                    try:
                        session.execute(
                            "UPDATE espacio SET estado = 'Disponible' WHERE id_espacio = :id;", 
                            {"id": id_espacio_maint}
                        )
                        session.commit()
                        st.success(f"✨ El espacio '{espacio_maint}' vuelve a estar disponible para el público.")
                    except Exception as e:
                        st.error(f"❌ Error al actualizar el estado: {e}")