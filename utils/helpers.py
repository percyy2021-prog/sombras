XP_POR_NIVEL = {
    1: 0,
    2: 2,
    3: 4,
    4: 6,
    5: 10,
    6: 16,
    7: 23,
    8: 31,
    9: 40,
    10: 50,
    11: 61,
    12: 71,
    13: 87,
    14: 102,
    15: 119,
    16: 139,
    17: 162,
    18: 188,
    19: 218,
    20: 253
}

def calcular_nivel(xp: int) -> int:
    
    nivel_atual = 1
    for nivel, xp_necessario in sorted(XP_POR_NIVEL.items()):
        if xp >= xp_necessario:
            nivel_atual = nivel
        else:
            break
    return nivel_atual
