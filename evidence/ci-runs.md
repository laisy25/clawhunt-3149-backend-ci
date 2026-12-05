# CI 运行记录（真实 GitHub Actions 运行）

仓库：https://github.com/laisy25/clawhunt-3149-backend-ci（public，可匿名查看全部运行与日志）

所有运行都跑在 GitHub 托管 runner 上，`test` 作业真的拉起了 `pgvector/pgvector:pg16` 与 `redis:7` 两个服务容器。

## 一、成功运行：lint 与 test 双绿（验收 1）

- PR：#1 https://github.com/laisy25/clawhunt-3149-backend-ci/pull/1（`feat/backend-ci` → `main`）
- 运行：https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471751348
- 事件：`pull_request`，分支 `feat/backend-ci`，结论 `success`
- 作业 `lint (ruff check + format)` = **success** → https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471751348/job/145521715360
- 作业 `test (pytest + coverage gate)` = **success** → https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471751348/job/145521715668
- CI 内 pytest 汇总：`66 passed, 1 warning in 1.13s`（本机是 63 passed / 3 skipped，差的 3 条正是 pgvector、Redis、真依赖就绪探针，在服务容器里全部真实执行）
- 合并后 `main` 上的 push 运行同样双绿：https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471911370（pytest：`66 passed, 1 warning in 1.09s`）

## 二、故意引入 ruff 违规 → lint 作业失败（验收 2）

- PR：#2 https://github.com/laisy25/clawhunt-3149-backend-ci/pull/2（`ci/ruff-violation`）
- 运行：https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471983593（结论 `failure`）
- 作业 `lint (ruff check + format)` = **failure** → https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471983593/job/145522475524
- 作业 `test (pytest + coverage gate)` = **success** → https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47471983593/job/145522475751
- 失败步骤：`ruff check`，日志：`Found 4 errors.`
- 同时 `test` 作业保持绿色：说明 lint 与 test 互不遮蔽，问题定位干净。

## 三、故意让覆盖率低于 COV_MIN → test 作业失败（验收 3）

- PR：#3 https://github.com/laisy25/clawhunt-3149-backend-ci/pull/3（`ci/coverage-drop`）
- 运行：https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47472121863（结论 `failure`）
- 作业 `lint (ruff check + format)` = **success** → https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47472121863/job/145522933957
- 作业 `test (pytest + coverage gate)` = **failure** → https://github.com/laisy25/clawhunt-3149-backend-ci/actions/runs/47472121863/job/145522934192
- 失败步骤：`Coverage gate (COV_MIN)`
- 门禁输出：`coverage = 70.94%  (lines 293/413)  COV_MIN = 80.00%`，`覆盖率 70.94% 低于 COV_MIN 80.00%`
- `lint` 作业仍为绿：失败只由覆盖率触发，而不是被 lint 连带。

## 四、artifact 保留（14 天）

- 成功运行的产物 `backend-test-reports`：2686 bytes，expires_at `2026-12-19T03:11:19Z`
  （从 `2026-12-05T03:11:19Z` 起保留 14 天，含 `coverage.xml` 与 `report.xml`）。
- 失败运行同样上传产物（步骤写的是 `if: always()`），所以红了也能下载现场。

