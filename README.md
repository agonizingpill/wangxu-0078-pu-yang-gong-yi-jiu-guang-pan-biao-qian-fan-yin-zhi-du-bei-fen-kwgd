# 谱扬 · 公益旧光盘标签反印和只读备份校勘

潮桥社区影像室由一位档案主管和三名归档志愿者维护。以往在 `潮桥旧盘卡片.csv` 写盘号、标签照片和授权，把读回摘要留在另一份登记里。反印标签、同色不同盘与错配授权会使备份出库记录失真。谱扬比对合成光学指纹、实物盘环、归档许可与独立声明的摘要，向档案接收方签发绑定读回内容的清单。演示仅存合成特征、摘要和凭证号。

## 启动

```bash
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
docker compose port gateway 80
```

Nginx、FastAPI、Python worker、PostgreSQL、Redis 五服务。宿主端口见 `.env.example`。API 定义在 `/openapi.json`。本地安装后端依赖，配置 `PROJECT_ID`、`DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`，再启动 `uvicorn main:app` 与 `python -m core.queue_worker`。业务在 `backend/domain/`，约束在 `backend/migrations/`。MIT License。

主管 `admin / admin-wangxu-demo` 登记授权、独立签清单。志愿者 `operator / operator-wangxu-demo` 录光学标签、反面实物及只读回执。观察员 `viewer / viewer-wangxu-demo` 查询。访问领域接口前从 `/auth/login` 获取 JWT。seed 提供三张合成光盘及三种许可。

## 当班

1. 08:45 查 `DISC-TIDE` 的许可、标签原型及声明摘要。
2. 09:00 登反印图样的感知哈希和六个测量地标。
3. 09:15 运行只比对标记的近邻校勘，区分正/反与同色异盘。
4. 09:30 核验盘面背面 `RING-TIDE` 实物号。
5. 10:00 录离线只读回执及确切摘要。没有反面、标签不匹配、不可归档许可、或摘要错时拒绝。
6. 10:30 由独立主管签发绑定实物和摘要的清单。
7. 10:45 观察者复核签单指纹。

64 位汉明距离占 65%，六地标平均差占 35%，比较每盘原型和镜像，接受距离不超 0.20 且最佳与次佳至少相差 0.055。镜像行反转并逆序到位，枚举 `face`/`mirrored` 对应 `label_metric.py` 和模型迁移。授权枚举在 `catalog.py`。SHA-256 精确匹配独立于光学近似，仅当读回和许可证据齐全才签。

## 捐赠登记认领

捐来的旧盘常装错盒，先入 `POST /registrations` 登记，盘号留空。标签照片 `POST /registrations/{code}/labels` 与背面盘环查验 `POST /registrations/{code}/ring-checks` 谁先录都行，各可补拍多次，核对时只取各自最新一条。`POST /registrations/{code}/recheck` 判读最新标签（分清 `face`/`mirrored`）：距离不超 0.20、领先幅度至少 0.055，且最新盘环号与认出档案的实物环一致才认领成功，回填盘号并把这两条证据提升为标签查验、判读和反面见证，只有这份登记能进入只读校验（沿用 `POST /labels/{标签照片号}/readbacks` 及清单签发）。有疑义先挂起，`hold_reason` 记 `label_uncertain`/`ring_mismatch`/`accession_claimed`，补拍后再核对；重试只作用于原登记，不新增登记，已认领的重试直接返回原认领。同一盘被两份登记同时认领时，档案行锁加 `registration_claims.accession_code` 唯一约束只放行一份，另一份挂起。认领后证据封存。`GET /registrations/{code}/claim` 可查认领用的是哪张标签照片和哪次盘环查验。
