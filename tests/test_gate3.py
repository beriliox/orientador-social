import ensayo_demo
import verificar_gate3 as gate


def test_un_paso_falla_si_no_se_ve_lo_esperado():
    assert ensayo_demo.evaluar('{"estado": "bloqueada"}', ["Bloqueada"]) == []
    assert ensayo_demo.evaluar("Traceback...", ["No se pudo responder"]) == ["No se pudo responder"]


def test_el_respaldo_de_otra_demo_no_sirve():
    assert not ensayo_demo.respaldo_vigente("## Paso 1: otra cosa")


def test_un_no_compensable_reprueba_aunque_sobre_puntaje():
    todo = {fuente: (1, 1) for fuente in gate.FUENTES}
    assert gate.informe(todo)[1]
    assert sum(puntos for _, _, puntos, _ in gate.puntuar(todo)) == 100
    assert not gate.informe(todo | {"servicio": (0, 1)})[1]
