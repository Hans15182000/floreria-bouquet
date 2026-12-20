# -*- coding: utf-8 -*-
"""FLORERÍA - Diseñador de bouquets y reservas.
Instalar: py -m pip install streamlit pillow
Ejecutar: py -m streamlit run app_floreria.py
"""

import hashlib
import hmac
import json
import secrets
import sqlite3
import urllib.parse
from datetime import date, datetime
from pathlib import Path

import streamlit as st
from PIL import Image

# =====================================================
# CONFIGURACIÓN Y ARCHIVOS
# =====================================================

BASE = Path(__file__).parent
DATA = BASE / "datos_floreria"
FOTOS = DATA / "fotos"
DB = DATA / "floreria.db"
CONFIG = DATA / "config.json"

FOTOS.mkdir(parents=True, exist_ok=True)

CONFIG_BASE = {
    "nombre": "Florería Rosas & Detalles",
    "whatsapp": "51999999999",
    "precio_rosa": 5.0,
    "papeles": {
        "Coreano mate": 8,
        "Coreano brillante": 10,
        "Coreano texturizado": 12,
        "Coreano premium": 15
    },
    "tamanos": {
        "Pequeño": 10,
        "Mediano": 20,
        "Grande": 35,
        "Extra grande": 50
    },
    "arreglos": {
        "Bouquet clásico": 15,
        "Bouquet corazón": 25,
        "Bouquet redondo": 20,
        "Bouquet con peluche": 35,
        "Bouquet con chocolates": 30
    },
    "extras": {
        "Tarjeta personalizada": 3,
        "Moño especial": 5,
        "Luces LED": 8,
        "Envoltura adicional": 6
    },
    "descuento": 10,
    "descuento_inicio": date.today().isoformat(),
    "descuento_fin": date.today().isoformat(),
    "adelanto": 50,
    "galeria": {},
    "admin_salt": "",
    "admin_hash": ""
}


def cargar_config():
    if CONFIG.exists():
        try:
            actual = json.loads(
                CONFIG.read_text(encoding="utf-8")
            )
            return {**CONFIG_BASE, **actual}
        except (OSError, json.JSONDecodeError):
            pass

    resultado = dict(CONFIG_BASE)

    # Contraseña inicial: Rosas2026!
    salt = secrets.token_hex(16)

    resultado["admin_salt"] = salt
    resultado["admin_hash"] = hashlib.pbkdf2_hmac(
        "sha256",
        b"Rosas2026!",
        salt.encode(),
        200_000
    ).hex()

    guardar_config(resultado)
    return resultado


def guardar_config(cfg):
    CONFIG.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        200_000
    ).hex()


def verificar_clave(password, cfg):
    if not cfg.get("admin_salt") or not cfg.get("admin_hash"):
        return False

    calculado = hash_password(password, cfg["admin_salt"])

    return hmac.compare_digest(
        calculado,
        cfg["admin_hash"]
    )


# =====================================================
# BASE DE DATOS
# =====================================================

def conectar():
    con = sqlite3.connect(DB)

    con.execute("""
        CREATE TABLE IF NOT EXISTS reservas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE,
            creado TEXT,
            cliente TEXT,
            telefono TEXT,
            fecha TEXT,
            horario TEXT,
            rosas INTEGER,
            papel TEXT,
            color TEXT,
            tamano TEXT,
            arreglo TEXT,
            extras TEXT,
            dedicatoria TEXT,
            total REAL,
            adelanto REAL,
            saldo REAL,
            estado TEXT
        )
    """)

    con.commit()
    return con


def guardar_reserva(r):
    con = conectar()

    con.execute("""
        INSERT INTO reservas (
            codigo, creado, cliente, telefono, fecha,
            horario, rosas, papel, color, tamano,
            arreglo, extras, dedicatoria, total,
            adelanto, saldo, estado
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, r)

    con.commit()
    con.close()


def obtener_reservas():
    con = conectar()

    filas = con.execute("""
        SELECT codigo, creado, cliente, telefono,
        fecha, horario, rosas, papel, color, tamano,
        arreglo, extras, dedicatoria, total,
        adelanto, saldo, estado
        FROM reservas
        ORDER BY id DESC
    """).fetchall()

    con.close()
    return filas


# =====================================================
# FUNCIONES AUXILIARES
# =====================================================

def dinero(n):
    return f"S/ {n:,.2f}"


def promo_activa(cfg, fecha):
    try:
        inicio = date.fromisoformat(cfg["descuento_inicio"])
        fin = date.fromisoformat(cfg["descuento_fin"])

        return inicio <= fecha <= fin

    except ValueError:
        return False


def foto_para(cfg, arreglo, color):
    galeria = cfg.get("galeria", {})

    opciones = [
        f"{arreglo}|{color}",
        f"{arreglo}|Todos",
        "General|Todos"
    ]

    for clave in opciones:
        ruta = galeria.get(clave)

        if ruta and (BASE / ruta).exists():
            return BASE / ruta

    return None


# =====================================================
# INICIO DE LA PÁGINA
# =====================================================

st.set_page_config(
    page_title="Diseña tu bouquet",
    page_icon="🌹",
    layout="wide"
)

cfg = cargar_config()
conectar().close()

st.markdown("""
<style>

.stApp {
    background: #fff9f7;
}

.block-container {
    padding-top: 1.6rem;
    max-width: 1200px;
}

.hero {
    background: linear-gradient(120deg,#f8dce4,#fff1e8);
    padding: 28px;
    border-radius: 20px;
    text-align: center;
    margin-bottom: 20px;
}

.hero h1 {
    color: #873d52;
    margin: 0;
}

.hero p {
    color: #704b52;
    margin: 8px 0 0;
}

div.stButton > button {
    background: #a94765;
    color: white;
    border-radius: 10px;
    border: 0;
}

</style>
""", unsafe_allow_html=True)

st.markdown(
    f"""
    <div class="hero">
        <h1>🌷 {cfg["nombre"]}</h1>
        <p>Diseña un bouquet especial y reserva tu fecha</p>
    </div>
    """,
    unsafe_allow_html=True
)


# =====================================================
# ACCESO DEL ADMINISTRADOR
# =====================================================

with st.sidebar:

    st.header("🔐 Administración")

    if st.session_state.get("admin_ok", False):

        st.success("Sesión de administrador activa")

        if st.button("Cerrar sesión", use_container_width=True):
            st.session_state.admin_ok = False
            st.rerun()

    else:

        clave = st.text_input(
            "Contraseña",
            type="password",
            key="login_admin"
        )

        if st.button("Ingresar", use_container_width=True):

            if verificar_clave(clave, cfg):
                st.session_state.admin_ok = True
                st.rerun()

            else:
                st.error("Contraseña incorrecta")

    st.caption(
        "Contraseña inicial: Rosas2026! "
        "Cámbiala después de ingresar."
    )


# =====================================================
# PANEL PRIVADO DEL ADMINISTRADOR
# =====================================================

if st.session_state.get("admin_ok", False):

    st.subheader("⚙️ Panel privado de administración")

    pesta_admin = st.tabs([
        "Precios y promociones",
        "Fotografías",
        "Reservas",
        "Seguridad"
    ])

    # -------------------------------------------------
    # PRECIOS Y PROMOCIONES
    # -------------------------------------------------

    with pesta_admin[0]:

        with st.form("precios_form"):

            nombre = st.text_input(
                "Nombre de la florería",
                cfg["nombre"]
            )

            whatsapp = st.text_input(
                "WhatsApp con código de país",
                cfg["whatsapp"]
            )

            precio_rosa = st.number_input(
                "Precio por rosa (S/)",
                min_value=0.0,
                value=float(cfg["precio_rosa"]),
                step=0.5
            )

            st.markdown("### Papel coreano")

            papeles = {
                k: st.number_input(
                    k,
                    min_value=0.0,
                    value=float(v),
                    key=f"p_{k}"
                )
                for k, v in cfg["papeles"].items()
            }

            st.markdown("### Tamaños")

            tamanos = {
                k: st.number_input(
                    k,
                    min_value=0.0,
                    value=float(v),
                    key=f"t_{k}"
                )
                for k, v in cfg["tamanos"].items()
            }

            st.markdown("### Tipos de arreglo")

            arreglos = {
                k: st.number_input(
                    k,
                    min_value=0.0,
                    value=float(v),
                    key=f"a_{k}"
                )
                for k, v in cfg["arreglos"].items()
            }

            st.markdown("### Extras")

            extras_cfg = {
                k: st.number_input(
                    k,
                    min_value=0.0,
                    value=float(v),
                    key=f"e_{k}"
                )
                for k, v in cfg["extras"].items()
            }

            descuento = st.number_input(
                "Descuento (%)",
                min_value=0,
                max_value=90,
                value=int(cfg["descuento"])
            )

            f1 = st.date_input(
                "Inicio de promoción",
                value=date.fromisoformat(cfg["descuento_inicio"])
            )

            f2 = st.date_input(
                "Fin de promoción",
                value=date.fromisoformat(cfg["descuento_fin"])
            )

            adelanto = st.slider(
                "Porcentaje de adelanto",
                10, 100,
                int(cfg["adelanto"])
            )

            guardar = st.form_submit_button(
                "Guardar precios y promociones"
            )

            if guardar:

                if f2 < f1:
                    st.error("La fecha final debe ser posterior a la inicial.")

                elif len(whatsapp) < 8 or not whatsapp.isdigit():
                    st.error("Escribe el WhatsApp con código de país y solo números.")

                else:

                    cfg.update({
                        "nombre": nombre.strip(),
                        "whatsapp": whatsapp,
                        "precio_rosa": precio_rosa,
                        "papeles": papeles,
                        "tamanos": tamanos,
                        "arreglos": arreglos,
                        "extras": extras_cfg,
                        "descuento": descuento,
                        "descuento_inicio": f1.isoformat(),
                        "descuento_fin": f2.isoformat(),
                        "adelanto": adelanto
                    })

                    guardar_config(cfg)

                    st.success("Configuración guardada.")
                    st.rerun()

    # -------------------------------------------------
    # GALERÍA DE FOTOGRAFÍAS
    # -------------------------------------------------

    with pesta_admin[1]:

        st.write(
            "Sube fotografías propias o imágenes generadas "
            "para mostrar referencias a tus clientes."
        )

        st.info(
            "Puedes subir fotografías reales de tus trabajos "
            "o imágenes generadas con inteligencia artificial."
        )

        with st.form("foto_form", clear_on_submit=True):

            categoria = st.selectbox(
                "Tipo de arreglo",
                ["General", *cfg["arreglos"].keys()]
            )

            color_foto = st.selectbox(
                "Color del papel",
                [
                    "Todos", "Rosado", "Rojo", "Blanco",
                    "Negro", "Lila", "Celeste", "Dorado"
                ]
            )

            archivo = st.file_uploader(
                "Selecciona una fotografía",
                type=["jpg", "jpeg", "png", "webp"]
            )

            guardar_foto = st.form_submit_button(
                "Guardar fotografía"
            )

            if guardar_foto:

                if archivo is None:
                    st.error("Primero selecciona una fotografía.")

                else:

                    clave_foto = f"{categoria}|{color_foto}"

                    extension = Path(archivo.name).suffix.lower()

                    nombre_archivo = (
                        f"foto_{secrets.token_hex(8)}{extension}"
                    )

                    destino = FOTOS / nombre_archivo

                    destino.write_bytes(archivo.getvalue())

                    cfg.setdefault("galeria", {})[clave_foto] = str(
                        destino.relative_to(BASE)
                    )

                    guardar_config(cfg)

                    st.success("Fotografía guardada correctamente.")
                    st.rerun()

        if cfg.get("galeria"):

            st.markdown("### Fotografías registradas")

            for clave_foto, ruta in cfg["galeria"].items():

                ruta_completa = BASE / ruta

                c1, c2 = st.columns([1, 3])

                if ruta_completa.exists():
                    c1.image(str(ruta_completa), width=120)

                c2.write(clave_foto)
                c2.caption(ruta)

    # -------------------------------------------------
    # RESERVAS
    # -------------------------------------------------

    with pesta_admin[2]:

        reservas = obtener_reservas()

        if reservas:

            columnas = [
                "Código", "Registro", "Cliente", "Celular",
                "Fecha", "Horario", "Rosas", "Papel",
                "Color", "Tamaño", "Arreglo", "Extras",
                "Dedicatoria", "Total", "Adelanto",
                "Saldo", "Estado"
            ]

            st.dataframe(
                [dict(zip(columnas, r)) for r in reservas],
                use_container_width=True
            )

            csv = "\ufeff" + "\n".join(
                [
                    ",".join(columnas)
                ] + [
                    ",".join(
                        '"' + str(x).replace('"', '""') + '"'
                        for x in r
                    )
                    for r in reservas
                ]
            )

            st.download_button(
                "Descargar reservas CSV",
                data=csv.encode("utf-8"),
                file_name="reservas_floreria.csv",
                mime="text/csv"
            )

        else:
            st.info("Todavía no hay reservas registradas.")

    # -------------------------------------------------
    # SEGURIDAD
    # -------------------------------------------------

    with pesta_admin[3]:

        st.warning(
            "Cambia la contraseña inicial antes de compartir tu página."
        )

        with st.form("cambiar_clave"):

            actual = st.text_input(
                "Contraseña actual",
                type="password"
            )

            nueva = st.text_input(
                "Nueva contraseña",
                type="password"
            )

            repetir = st.text_input(
                "Repite la nueva contraseña",
                type="password"
            )

            if st.form_submit_button("Actualizar contraseña"):

                if not verificar_clave(actual, cfg):
                    st.error("La contraseña actual no coincide.")

                elif len(nueva) < 10:
                    st.error("Usa al menos 10 caracteres.")

                elif nueva != repetir:
                    st.error("Las contraseñas nuevas no coinciden.")

                else:

                    salt = secrets.token_hex(16)

                    cfg["admin_salt"] = salt

                    cfg["admin_hash"] = hash_password(
                        nueva,
                        salt
                    )

                    guardar_config(cfg)

                    st.success(
                        "Contraseña actualizada correctamente."
                    )

    st.divider()

    st.subheader("Vista previa de la tienda")

    st.caption(
        "Cierra sesión para comprobar la vista que verá el público."
    )


# =====================================================
# TIENDA PÚBLICA
# =====================================================

else:

    st.subheader("1. 🌹 Diseña tu bouquet")

    izquierda, derecha = st.columns([1, 1.05], gap="large")

    with izquierda:

        cliente = st.text_input("Tu nombre")

        rosas = st.number_input(
            "Cantidad de rosas",
            min_value=1,
            max_value=200,
            value=12,
            step=1
        )

        papel = st.selectbox(
            "Tipo de papel coreano",
            list(cfg["papeles"].keys())
        )

        color = st.selectbox(
            "Color del papel",
            [
                "Rosado", "Rojo", "Blanco", "Negro",
                "Lila", "Celeste", "Dorado"
            ]
        )

        tamano = st.selectbox(
            "Tamaño",
            list(cfg["tamanos"].keys())
        )

        arreglo = st.selectbox(
            "Tipo de arreglo",
            list(cfg["arreglos"].keys())
        )

        extras = st.multiselect(
            "Detalles adicionales",
            list(cfg["extras"].keys())
        )

        dedicatoria = st.text_area(
            "Dedicatoria (opcional)",
            max_chars=250
        )

    # -------------------------------------------------
    # VISTA PREVIA DEL BOUQUET
    # -------------------------------------------------

    with derecha:

        st.markdown("### Así podría verse tu bouquet")

        imagen = foto_para(cfg, arreglo, color)

        if imagen:

            st.image(
                str(imagen),
                use_container_width=True,
                caption=f"Referencia: {arreglo} · Papel {color}"
            )

        else:

            st.info(
                "Todavía no hay una fotografía para esta combinación. "
                "La florería puede agregarla desde el panel privado."
            )

        st.caption(
            "La fotografía es una referencia visual. "
            "El resultado final puede variar según las flores y materiales disponibles."
        )

    # -------------------------------------------------
    # CÁLCULO DE PRECIOS
    # -------------------------------------------------

    total_extras = sum(
        float(cfg["extras"][x])
        for x in extras
    )

    subtotal = (
        rosas * float(cfg["precio_rosa"])
        + float(cfg["papeles"][papel])
        + float(cfg["tamanos"][tamano])
        + float(cfg["arreglos"][arreglo])
        + total_extras
    )

    st.subheader("2. 📅 Fecha de reserva")

    fecha_reserva = st.date_input(
        "¿Para qué fecha necesitas tu bouquet?",
        min_value=date.today(),
        value=date.today()
    )

    horario = st.selectbox(
        "Horario preferido",
        [
            "10:00 a. m. - 12:00 p. m.",
            "12:00 p. m. - 2:00 p. m.",
            "2:00 p. m. - 4:00 p. m.",
            "4:00 p. m. - 6:00 p. m."
        ]
    )

    descuento = (
        subtotal * cfg["descuento"] / 100
        if promo_activa(cfg, fecha_reserva)
        else 0
    )

    total = max(0, subtotal - descuento)

    adelanto = total * cfg["adelanto"] / 100

    saldo = total - adelanto

    # -------------------------------------------------
    # COTIZACIÓN
    # -------------------------------------------------

    st.subheader("3. 🧾 Cotización")

    a, b, c = st.columns(3)

    a.metric("Subtotal", dinero(subtotal))
    b.metric("Descuento", f"- {dinero(descuento)}")
    c.metric("Total", dinero(total))

    st.write(
        f"**Adelanto ({cfg['adelanto']}%):** "
        f"{dinero(adelanto)}"
    )

    st.write(
        f"**Saldo pendiente:** {dinero(saldo)}"
    )

    if descuento:
        st.success(
            f"¡Promoción aplicada: {cfg['descuento']}%!"
        )

    # -------------------------------------------------
    # RESERVA Y WHATSAPP
    # -------------------------------------------------

    st.subheader("4. 📲 Reserva y WhatsApp")

    telefono_cliente = st.text_input(
        "Tu celular de contacto"
    )

    if st.button(
        "Guardar reserva y preparar WhatsApp",
        use_container_width=True
    ):

        if not cliente.strip() or not telefono_cliente.strip():

            st.error("Completa tu nombre y celular.")

        elif cfg["whatsapp"] == "51999999999":

            st.error(
                "La florería debe configurar su WhatsApp "
                "desde el panel privado."
            )

        else:

            codigo = datetime.now().strftime(
                "BQT%Y%m%d%H%M%S"
            )

            extras_txt = (
                ", ".join(extras)
                if extras
                else "Ninguno"
            )

            reserva = (
                codigo,
                datetime.now().isoformat(timespec="minutes"),
                cliente.strip(),
                telefono_cliente.strip(),
                fecha_reserva.isoformat(),
                horario,
                int(rosas),
                papel,
                color,
                tamano,
                arreglo,
                extras_txt,
                dedicatoria,
                round(total, 2),
                round(adelanto, 2),
                round(saldo, 2),
                "Pendiente de confirmación"
            )

            guardar_reserva(reserva)

            mensaje = (
                f"Hola, quiero reservar un bouquet.\n"
                f"Código: {codigo}\n"
                f"Nombre: {cliente}\n"
                f"Celular: {telefono_cliente}\n"
                f"Fecha: {fecha_reserva:%d/%m/%Y} - {horario}\n"
                f"Rosas: {rosas}\n"
                f"Papel: {papel} ({color})\n"
                f"Tamaño: {tamano}\n"
                f"Arreglo: {arreglo}\n"
                f"Extras: {extras_txt}\n"
                f"Dedicatoria: {dedicatoria or 'Sin dedicatoria'}\n"
                f"Total: {dinero(total)}\n"
                f"Adelanto: {dinero(adelanto)}\n"
                f"Saldo: {dinero(saldo)}\n"
                "Por favor, confirmen disponibilidad y datos de pago."
            )

            url = (
                f"https://wa.me/{cfg['whatsapp']}"
                f"?text={urllib.parse.quote(mensaje)}"
            )

            st.success(
                f"Reserva {codigo} guardada correctamente."
            )

            st.link_button(
                "Enviar pedido por WhatsApp",
                url,
                use_container_width=True
            )


# =====================================================
# PIE DE PÁGINA
# =====================================================

st.divider()

st.caption(
    "Florería · Diseña tu bouquet · "
    "Precios, fotografías y reservas."
)
