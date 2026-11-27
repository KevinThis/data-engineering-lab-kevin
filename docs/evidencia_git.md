# Evidencia de Git

> Salida real de los comandos en el equipo del alumno, 27 de noviembre de 2026.

## Flujo

Repositorio: https://github.com/KevinThis/data-engineering-lab-kevin

1. `main`: commit inicial con `.gitignore`.
2. `feature/preparacion-csv`: rama con el trabajo de la actividad.
   `logs/`, `data/processed/`, `data/rejected/` y `data/temp/` quedan excluidos por `.gitignore`.
3. Pull request `feature/preparacion-csv` → `main` para revisión y merge, como en el flujo del curso.

## Comandos

```powershell
git init
git branch -M main
git add .gitignore
git commit -m "chore: configurar gitignore del proyecto"
git remote add origin https://github.com/KevinThis/data-engineering-lab-kevin.git
git push -u origin main

git switch -c feature/preparacion-csv
git add README.md requirements.txt src tests data/incoming docs
git commit -m "feat: preparación y validación de los cinco CSV del caso 14"
git push -u origin feature/preparacion-csv
```

## Salida

Ramas (`git branch -a`):

```
* feature/preparacion-csv
  main
  remotes/origin/feature/preparacion-csv
  remotes/origin/main
```

Commits (`git log --oneline --decorate -3`):

```
9932020 (HEAD -> feature/preparacion-csv, origin/feature/preparacion-csv) docs: registrar evidencia de rama y commit
3088988 feat: preparación y validación de los cinco CSV del caso 14
f8abb18 (origin/main, main) chore: configurar gitignore del proyecto
```

Autor y fecha (`git log -3 --format="%h | %an | %ad | %s" --date=iso`):

```
9932020 | Kevin Avendaño Ramirez | 2026-11-27 14:13:15 -0600 | docs: registrar evidencia de rama y commit
3088988 | Kevin Avendaño Ramirez | 2026-11-27 14:11:37 -0600 | feat: preparación y validación de los cinco CSV del caso 14
f8abb18 | Kevin Avendaño Ramirez | 2026-11-27 14:11:33 -0600 | chore: configurar gitignore del proyecto
```

Estado tras el commit del trabajo (`git status`):

```
On branch feature/preparacion-csv
Your branch is up to date with 'origin/feature/preparacion-csv'.

nothing to commit, working tree clean
```

Archivos versionados: 70. Ninguno pertenece a `logs/`, `data/processed/`, `data/rejected/`, `data/temp/` ni `.venv/`
(excluidos por `.gitignore`); esas salidas y `logs/pipeline.log` se entregan en el ZIP.

Pull request: `feature/preparacion-csv` → `main`
(https://github.com/KevinThis/data-engineering-lab-kevin/pull/new/feature/preparacion-csv).
