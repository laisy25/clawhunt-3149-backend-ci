# 后端 CI：ruff 检查 + pytest 服务容器（工单 S2-INFRA-012）

会员空间平台后端流水线：`.github/workflows/backend-ci.yml`，外加一个最小示例后端（FastAPI +
SQLAlchemy 2 + Alembic + PostgreSQL 16）用于证明流水线可用。所有数据均为虚构测试数据。

## 一、目录结构

```
.github/workflows/backend-ci.yml   # 交付主体：lint 作业 + test 作业
backend/
  app/                             # 最小示例后端
    main.py                        # create_app()，挂 /healthz 与 /api/v1
    config.py                      # 配置只从环境变量读（DATABASE_URL/REDIS_URL/APP_ENV/COV_MIN）
    db.py  models.py  schemas.py   # 引擎/会话、三张业务表、请求响应模型
    cache.py  probes.py            # Redis 缓存封装与两个就绪探针
    api/health.py  api/members.py  api/spaces.py
  alembic/versions/0001_initial_schema.py   # 一条迁移：vector 扩展条件启用 + 三张表
  scripts/check_coverage.py        # 覆盖率门禁，低于 COV_MIN 退 1
  tests/                           # 66 条用例（本机 63 passed / 3 条需真服务跳过），15 条断言 workflow 契约
  requirements.txt requirements-dev.txt pyproject.toml alembic.ini
evidence/                          # 本机等价验证记录与三条 CI 运行记录
```

## 二、流水线做了什么

触发：`pull_request` 与 `push` 到 `main`，`paths` 过滤 `backend/**`，并把
`.github/workflows/backend-ci.yml` 自己也纳入过滤（改流水线不会漏跑）。

`lint` 作业：Python 3.11 → `pip` 缓存按 `backend/requirements*.txt` 哈希 →
`ruff check backend` → `ruff format --check backend`。

`test` 作业：服务容器 `pgvector/pgvector:pg16` 与 `redis:7`，各自带 `--health-cmd`
（`pg_isready` / `redis-cli ping`）与重试次数，健康检查通过后作业才继续；随后
`alembic upgrade head`，再 `pytest -q --cov=app --cov-report=xml --junitxml=report.xml`，
最后跑覆盖率门禁 `scripts/check_coverage.py coverage.xml`（`COV_MIN` 默认 80）。
`coverage.xml` 与 `report.xml` 以 artifact 保留 14 天（`if: always()`，失败也留下现场）。

CI 变量写在 workflow `env`：`APP_ENV=ci`、`DATABASE_URL`、`REDIS_URL`、`COV_MIN`，口令是
本单专用的虚构值，不读任何 repository secret。

安全与成本：`permissions` 只有 `contents: read`；三个第三方 action 全部固定到 40 位提交
SHA；`concurrency` 按 ref 分组且 `cancel-in-progress: true`（同分支新提交取消旧运行）。

固定的三个 action（tag → 40 位提交 SHA，实测解析自 GitHub API）：

| action | tag | 固定到的提交 SHA |
| --- | --- | --- |
| `actions/checkout` | v4.2.2 | `11bd71901bbe5b1630ceea73d27597364c9af683` |
| `actions/setup-python` | v5.6.0 | `a26af69be951a213d495a4c3e4e4022e16d87065` |
| `actions/upload-artifact` | v4.6.0 | `65c4c4a1ddee5b72f698fdd19549f0f0fb45cf08` |

权限与并发片段：

```yaml
permissions:
  contents: read

concurrency:
  group: backend-ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

## 三、本地复跑

```bash
cd backend
python -m pip install -r requirements.txt -r requirements-dev.txt

# 换成本机可用的 PostgreSQL 16（示例用 55432 端口）
export DATABASE_URL="postgresql+psycopg://app@127.0.0.1:55432/app_ci"
export REDIS_URL="redis://127.0.0.1:6379/0"
export APP_ENV=ci COV_MIN=80

python -m alembic upgrade head
python -m ruff check .
python -m ruff format --check .
python -m pytest -q --cov=app --cov-report=xml --junitxml=report.xml
python scripts/check_coverage.py coverage.xml
```

没有 Redis 时缓存相关用例用 `fakeredis` 跑，`EXPECT_REDIS` / `EXPECT_PGVECTOR` 未设置时
三条真服务用例自动跳过——它们只在 CI 的服务容器里执行。

本机实测（PG 16 真库，Windows）：`63 passed, 3 skipped`，行覆盖率 97.99%，
`ruff check` 与 `ruff format --check` 均通过。门禁的两种结果也在本机跑过：`COV_MIN=80` 退 0（
`evidence/coverage-gate.txt`）、`COV_MIN=99` 退 1（`evidence/coverage-gate-trip.txt`）。
逐条输出见 `evidence/tests.txt`。

## 四、CI 运行记录

仓库：<https://github.com/laisy25/clawhunt-3149-backend-ci>（public，可匿名查看全部运行与日志）

| 场景 | 运行 | lint | test |
| --- | --- | --- | --- |
| PR #1 正常代码（验收 1） | [run 47471751348](https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471751348) | success | success（CI 内 66 passed，覆盖率 97.99%） |
| 合并后 main 推送 | [run 47471911370](https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471911370) | success | success |
| PR #2 故意 ruff 违规（验收 2） | [run 47471983593](https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471983593) | **failure**（`ruff check`：Found 4 errors） | success |
| PR #3 故意降低覆盖率（验收 3） | [run 47472121863](https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47472121863) | success | **failure**（`Coverage gate (COV_MIN)`：70.94% < 80%） |

两次故意失败的 PR 不合并，只作证据保留；逐条运行细节（作业、失败步骤、artifact 到期时间）见
`evidence/ci-runs.md`。

## 五、接入真实项目要改的地方

1. `paths` 与工作目录：示例把后端放在 `backend/`；真实仓库沿用同一布局即可，改目录只动
   `paths`、`working-directory` 与 `cache-dependency-path` 三处。
2. `DATABASE_URL` / `REDIS_URL`：示例用 127.0.0.1 + 服务容器映射端口；接托管库时改成
   `secrets.` 引用（本单不引入任何 secret，所以文件里不出现 secret 变量名）。
3. `COV_MIN`：当前 80。存量项目首次接入建议先用当前实测值起步，再逐步抬高。
4. 迁移里的 `vector` 扩展：镜像提供 pgvector 时才 `CREATE EXTENSION`，裸 PG16 上退化为
   no-op；知识库工单在此扩展就绪后加向量列即可。
5. 覆盖率口径：`--cov=app` 只统计业务包；`alembic/` 与 `tests/` 不计入。

## 六、边界

本单不含部署/发布流水线、镜像构建、E2E 与压测；也不含仓库分支保护规则与 CODEOWNERS 的
落地配置（需要仓库管理员权限），交付物只到可运行的工作流与可复跑的示例后端。
