from app.extensions import db
from app.models import Provincia


PROVINCIAS_ANGOLA = [
    ("BGO", "Bengo"),
    ("BGU", "Benguela"),
    ("BIE", "Bié"),
    ("CAB", "Cabinda"),
    ("CCU", "Cuando"),
    ("CUB", "Cubango"),
    ("CNN", "Cuanza Norte"),
    ("CUS", "Cuanza Sul"),
    ("CNO", "Cunene"),
    ("HUA", "Huambo"),
    ("HUI", "Huíla"),
    ("IBE", "Icolo e Bengo"),
    ("LNO", "Lunda Norte"),
    ("LSU", "Lunda Sul"),
    ("LUA", "Luanda"),
    ("MAL", "Malanje"),
    ("MOX", "Moxico"),
    ("MLE", "Moxico Leste"),
    ("NAM", "Namibe"),
    ("UIG", "Uíge"),
    ("ZAI", "Zaire"),
]


def carregar_provincias():

    criadas = 0
    atualizadas = 0

    for ordem, item in enumerate(
        PROVINCIAS_ANGOLA,
        start=1,
    ):

        codigo, nome = item

        provincia = db.session.execute(
            db.select(Provincia).where(
                Provincia.codigo == codigo
            )
        ).scalar_one_or_none()

        if provincia is None:

            provincia = Provincia(
                codigo=codigo,
                nome=nome,
                estado="ativo",
                ordem=ordem,
            )

            db.session.add(
                provincia
            )

            criadas += 1

        else:

            provincia.nome = nome
            provincia.estado = "ativo"
            provincia.ordem = ordem

            atualizadas += 1

    db.session.commit()

    return {
        "criadas": criadas,
        "atualizadas": atualizadas,
    }