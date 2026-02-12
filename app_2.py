import streamlit as st
import pandas as pd
import sqlite3
import io

# --- CONFIGURACIÓN DE LA BASE DE DATOS ---

def init_db():
    """Inicializa la base de datos y crea las tablas si no existen."""
    with sqlite3.connect('escuela.db') as conn:
        c = conn.cursor()
        # Tabla Alumnos
        c.execute('''
            CREATE TABLE IF NOT EXISTS alumnos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                edad INTEGER,
                grado TEXT
            )
        ''')
        # Tabla Materias
        c.execute('''
            CREATE TABLE IF NOT EXISTS materias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                descripcion TEXT
            )
        ''')
        # Tabla Asignaciones
        c.execute('''
            CREATE TABLE IF NOT EXISTS asignaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alumno_id INTEGER,
                materia_id INTEGER,
                FOREIGN KEY (alumno_id) REFERENCES alumnos (id),
                FOREIGN KEY (materia_id) REFERENCES materias (id)
            )
        ''')
        # Tabla Calificaciones
        c.execute('''
            CREATE TABLE IF NOT EXISTS calificaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alumno_id INTEGER,
                materia_id INTEGER,
                nota REAL,
                fecha DATE DEFAULT CURRENT_DATE,
                FOREIGN KEY (alumno_id) REFERENCES alumnos (id),
                FOREIGN KEY (materia_id) REFERENCES materias (id)
            )
        ''')
        conn.commit()

def run_query(query, params=(), return_data=False):
    """Ejecuta consultas SQL usando Context Manager para mayor seguridad."""
    with sqlite3.connect('escuela.db') as conn:
        c = conn.cursor()
        try:
            c.execute(query, params)
            if return_data:
                return c.fetchall()
            conn.commit()
            return True
        except Exception as e:
            st.error(f"Error en base de datos: {e}")
            return False

def generate_report_data(alumno_id):
    """Obtiene datos detallados y promedios para un alumno."""
    query = """
        SELECT a.nombre AS Alumno, m.nombre AS Materia, c.nota AS Calificacion, c.fecha AS Fecha
        FROM calificaciones c
        JOIN alumnos a ON c.alumno_id = a.id
        JOIN materias m ON c.materia_id = m.id
        WHERE c.alumno_id = ?
        ORDER BY c.fecha ASC
    """
    data = run_query(query, (alumno_id,), return_data=True)
    if data:
        df = pd.DataFrame(data, columns=['Alumno', 'Materia', 'Calificacion', 'Fecha'])
        df_summary = df.groupby(['Alumno', 'Materia']).agg(
            Promedio_Materia=('Calificacion', 'mean'),
            Total_Notas=('Calificacion', 'count')
        ).reset_index()
        return df, df_summary
    return pd.DataFrame(), pd.DataFrame()

# --- INTERFAZ DE USUARIO ---

def main():
    st.set_page_config(page_title="Gestión Escolar Pro", layout="wide", page_icon="📚")
    st.title("📚 Sistema de Gestión Escolar")
    init_db()

    menu = ["Inicio", "Alumnos", "Materias", "Asignar Materias", "Calificaciones"]
    choice = st.sidebar.selectbox("Navegación", menu)

    # ---------------- MÓDULO INICIO (NUEVO) ----------------
    if choice == "Inicio":
        st.header("Resumen del Sistema")
        col1, col2, col3 = st.columns(3)
        
        num_alumnos = run_query("SELECT COUNT(*) FROM alumnos", return_data=True)[0][0]
        num_materias = run_query("SELECT COUNT(*) FROM materias", return_data=True)[0][0]
        prom_global = run_query("SELECT AVG(nota) FROM calificaciones", return_data=True)[0][0] or 0

        col1.metric("Total Alumnos", num_alumnos)
        col2.metric("Materias Activas", num_materias)
        col3.metric("Promedio Global", f"{prom_global:.2f}")

        st.info("Utilice el menú lateral para gestionar la información de la institución.")

    # ---------------- MÓDULO ALUMNOS ----------------
    elif choice == "Alumnos":
        st.header("Gestión de Alumnos")
        tab1, tab2, tab3 = st.tabs(["➕ Nuevo Alumno", "📋 Listado", "✏️ Editar/Borrar"])
        
        with tab1:
            with st.form("add_alumno"):
                nombre = st.text_input("Nombre Completo")
                edad = st.number_input("Edad", min_value=1, max_value=100, value=15)
                grado = st.text_input("Grado/Curso")
                if st.form_submit_button("Guardar Alumno"):
                    if nombre:
                        run_query("INSERT INTO alumnos (nombre, edad, grado) VALUES (?,?,?)", (nombre, edad, grado))
                        st.success(f"Alumno {nombre} guardado.")
                        st.rerun()
                    else:
                        st.warning("El nombre es obligatorio.")

        with tab2:
            data = run_query("SELECT * FROM alumnos", return_data=True)
            df = pd.DataFrame(data, columns=['ID', 'Nombre', 'Edad', 'Grado'])
            st.dataframe(df, use_container_width=True, hide_index=True)

        with tab3:
            data = run_query("SELECT id, nombre FROM alumnos", return_data=True)
            if data:
                opciones = {f"{id} - {nombre}": id for id, nombre in data}
                seleccion = st.selectbox("Seleccionar Alumno", list(opciones.keys()))
                id_sel = opciones.get(seleccion)
                datos_actuales = run_query("SELECT * FROM alumnos WHERE id=?", (id_sel,), return_data=True)[0]
                
                with st.form("edit_alumno"):
                    c1, c2 = st.columns(2)
                    new_nombre = c1.text_input("Nombre", value=datos_actuales[1])
                    new_edad = c2.number_input("Edad", value=datos_actuales[2])
                    new_grado = st.text_input("Grado", value=datos_actuales[3])
                    
                    update = st.form_submit_button("Actualizar")
                    delete = st.form_submit_button("Eliminar Alumno", type="primary")
                    
                    if update:
                        run_query("UPDATE alumnos SET nombre=?, edad=?, grado=? WHERE id=?", (new_nombre, new_edad, new_grado, id_sel))
                        st.success("Datos actualizados.")
                        st.rerun()
                    if delete:
                        run_query("DELETE FROM alumnos WHERE id=?", (id_sel,))
                        run_query("DELETE FROM asignaciones WHERE alumno_id=?", (id_sel,))
                        run_query("DELETE FROM calificaciones WHERE alumno_id=?", (id_sel,))
                        st.warning("Alumno eliminado.")
                        st.rerun()

    # ---------------- MÓDULO MATERIAS ----------------
    elif choice == "Materias":
        st.header("Gestión de Materias")
        c1, c2 = st.columns([1, 2])
        with c1:
            with st.form("add_materia"):
                nombre_mat = st.text_input("Nombre Materia")
                desc_mat = st.text_area("Descripción")
                if st.form_submit_button("Crear Materia"):
                    run_query("INSERT INTO materias (nombre, descripcion) VALUES (?,?)", (nombre_mat, desc_mat))
                    st.rerun()
        with c2:
            data = run_query("SELECT * FROM materias", return_data=True)
            df_mat = pd.DataFrame(data, columns=['ID', 'Nombre', 'Descripción'])
            st.dataframe(df_mat, use_container_width=True, hide_index=True)
            if not df_mat.empty:
                materia_del = st.selectbox("Eliminar materia:", df_mat['Nombre'])
                if st.button("Eliminar"):
                    id_m = df_mat[df_mat['Nombre'] == materia_del]['ID'].values[0]
                    run_query("DELETE FROM materias WHERE id=?", (int(id_m),))
                    st.rerun()

    # ---------------- MÓDULO ASIGNACIÓN ----------------
    elif choice == "Asignar Materias":
        st.header("Plan de Estudios")
        alumnos = run_query("SELECT id, nombre FROM alumnos", return_data=True)
        materias = run_query("SELECT id, nombre FROM materias", return_data=True)

        if alumnos and materias:
            dict_alumnos = {nombre: id for id, nombre in alumnos}
            dict_materias = {nombre: id for id, nombre in materias}
            alumno_sel = st.selectbox("Alumno:", list(dict_alumnos.keys()))
            id_alumno = dict_alumnos[alumno_sel]

            asignadas_raw = run_query("SELECT m.nombre FROM materias m JOIN asignaciones a ON m.id = a.materia_id WHERE a.alumno_id = ?", (id_alumno,), return_data=True)
            asignadas_actuales = [x[0] for x in asignadas_raw]

            nuevas = st.multiselect("Materias Asignadas:", list(dict_materias.keys()), default=asignadas_actuales)

            if st.button("Actualizar Plan"):
                run_query("DELETE FROM asignaciones WHERE alumno_id=?", (id_alumno,))
                for m_nombre in nuevas:
                    run_query("INSERT INTO asignaciones (alumno_id, materia_id) VALUES (?,?)", (id_alumno, dict_materias[m_nombre]))
                st.success("Plan actualizado.")
        else:
            st.warning("Se requieren alumnos y materias registrados.")

    # ---------------- MÓDULO CALIFICACIONES ----------------
    elif choice == "Calificaciones":
        st.header("Notas y Reportes")
        alumnos = run_query("SELECT id, nombre FROM alumnos", return_data=True)
        
        if alumnos:
            dict_alumnos = {nombre: id for id, nombre in alumnos}
            tab_ingreso, tab_reporte = st.tabs(["📝 Registro", "📊 Boletín y Exportación"])

            with tab_ingreso:
                alumno_calif = st.selectbox("Seleccione Alumno:", list(dict_alumnos.keys()), key="reg_alumno")
                id_alumno_calif = dict_alumnos[alumno_calif]
                
                materias_asig = run_query("SELECT m.id, m.nombre FROM materias m JOIN asignaciones a ON m.id = a.materia_id WHERE a.alumno_id = ?", (id_alumno_calif,), return_data=True)
                
                if materias_asig:
                    dict_mat_asig = {nombre: id for id, nombre in materias_asig}
                    col_m, col_n, col_b = st.columns([2, 1, 1])
                    materia_calif = col_m.selectbox("Materia", list(dict_mat_asig.keys()))
                    nota = col_n.number_input("Nota", 0.0, 10.0, 5.0, 0.1)
                    if col_b.button("Guardar Nota", use_container_width=True):
                        run_query("INSERT INTO calificaciones (alumno_id, materia_id, nota) VALUES (?,?,?)", (id_alumno_calif, dict_mat_asig[materia_calif], nota))
                        st.success("Nota guardada")
                        st.rerun()
                    
                    st.divider()
                    notas_data = run_query("SELECT m.nombre, c.nota, c.fecha FROM calificaciones c JOIN materias m ON c.materia_id = m.id WHERE c.alumno_id = ? ORDER BY c.fecha DESC", (id_alumno_calif,), return_data=True)
                    df_notas = pd.DataFrame(notas_data, columns=['Materia', 'Nota', 'Fecha'])
                    st.dataframe(df_notas, use_container_width=True)
                else:
                    st.warning("Este alumno no tiene materias asignadas.")

            with tab_reporte:
                alumno_rep = st.selectbox("Seleccione Alumno:", list(dict_alumnos.keys()), key="rep_alumno")
                id_alumno_rep = dict_alumnos[alumno_rep]
                df_all, df_sum = generate_report_data(id_alumno_rep)

                if not df_all.empty:
                    # Visualización
                    st.subheader(f"Rendimiento de {alumno_rep}")
                    st.line_chart(df_all, x="Fecha", y="Calificacion", color="Materia")
                    
                    st.write("### Promedios por Materia")
                    st.table(df_sum[['Materia', 'Promedio_Materia', 'Total_Notas']])

                    # Exportación Mejorada
                    buffer = io.BytesIO()
                    with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
                        df_sum.to_excel(writer, sheet_name='Resumen', index=False)
                        df_all.to_excel(writer, sheet_name='Detalle', index=False)
                    
                    st.download_button(
                        label="📥 Descargar Excel",
                        data=buffer.getvalue(),
                        file_name=f"Boletin_{alumno_rep}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )
                else:
                    st.info("Sin datos de calificaciones.")
        else:
            st.warning("Registre alumnos primero.")

if __name__ == '__main__':
    main()