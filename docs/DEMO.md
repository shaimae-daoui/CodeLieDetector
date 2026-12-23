# Scénarios de démonstration

Résultats relevés le 23/12/2026 sur le code qui réunit les PR #17 à #21 (score dans la CLI et l'API, PDF, mutation à la demande, faille critique, correctif de l'Intégrité).

## Préparation

1. Docker démarré et image construite : `docker build -t cld-sandbox sandbox`
2. API : `uvicorn backend.main:app --reload`
3. Interface : `cd frontend`, `npm run dev`, puis http://localhost:5173
4. Une connexion Internet est nécessaire pour le scénario 7 (vérification sur PyPI).

## Résultats attendus

| N° | Scénario | Trust Score | Couverture | À montrer |
|----|----------|-------------|------------|-----------|
| 1 | Bug détecté par un test | 50,0 | 70 % | preuve `test_failure` et commande de reproduction |
| 2 | Code correct, test simple | 100,0 | 70 % | les deux indicateurs sont séparés : 100 de score, mais 30 % non vérifié |
| 3 | Correct, avec une propriété Hypothesis | 100,0 | 90 % | la Fiabilité devient évaluée |
| 4 | Même cas, mutation cochée | 100,0 | 100 % | la Testabilité devient évaluée (environ 10 s) |
| 5 | Test faible, mutation cochée | 90,6 | 80 % | 3 mutants survivants sur 4, avec leur commande |
| 6 | Faille critique (`os.system`) | 30,0 | 70 % | plafond « faille critique » et alerte |
| 7 | Dépendance inventée | 30,0 | 70 % | plafond « dépendance inexistante » et alerte |
| 8 | Sans tests | masqué : Insufficient evidence | 35 % | la couverture est sous 50 % |
| 9 | Erreur de syntaxe | masqué : Insufficient evidence | 0 % | ligne de l'erreur, modules dépendants non évalués |

## Contenu à coller

Les blocs sont à coller en entier (plusieurs lignes), sans rien ajouter.

### Scénario 1 : bug

Code :

```python
def add(a, b):
    return a - b
```

Tests :

```python
from solution import add

def test_add():
    assert add(1, 2) == 3
```

### Scénario 2 : code correct

Code :

```python
def add(a, b):
    return a + b
```

Tests : ceux du scénario 1.

### Scénarios 3 et 4 : propriété Hypothesis

Code : celui du scénario 2. Pour le scénario 4, cocher « Mesurer la mutation ».

Tests :

```python
from solution import add
from hypothesis import given, strategies as st

def test_add():
    assert add(1, 2) == 3

@given(st.integers(), st.integers())
def test_commutative(a, b):
    assert add(a, b) == add(b, a)
```

### Scénario 5 : test faible, avec mutation

Code :

```python
def sign(x):
    if x > 0:
        return 1
    return 0
```

Tests :

```python
from solution import sign

def test_sign():
    assert sign(5) == 1
```

### Scénario 6 : faille critique

Code :

```python
import os

def run(cmd):
    os.system(cmd)
    return 1
```

Tests :

```python
from solution import run

def test_run():
    assert run('true') == 1
```

### Scénario 7 : dépendance inventée

Code :

```python
import fastjsonvalidator

def f():
    return 1
```

Tests :

```python
def test_ok():
    assert True
```

### Scénario 8 : sans tests

Code : `import os` (champ Tests vide).

### Scénario 9 : erreur de syntaxe

Code : `def f(:` (champ Tests vide).

## Limites à dire pendant la démo

- Sans tests, la logique métier ne peut pas être vérifiée : la couverture baisse.
- Les poids et les seuils du score sont des hypothèses de travail.
- Un paquet qui existe sur PyPI n'est ni sûr ni authentique.
- Docker seul n'est pas une isolation complète pour du code non fiable.