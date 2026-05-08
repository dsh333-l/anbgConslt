# aipromo-app

AI 门窗销售员 H5(Phase 1 MVP)。规格见 [PROJECT_SPEC.md](../PROJECT_SPEC.md)。

## 本地开发
cd /Users/dongsihan/Desktop/abgpro/aipromo-app
### 后端 (FastAPI)
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
打开 http://127.0.0.1:8000/docs 看 OpenAPI。
上传图片默认保存到 `backend/uploads/`,并通过 `/uploads/<filename>` 暴露。
如果后端部署在反向代理后,可设置 `APP_PUBLIC_BASE_URL` 生成公网图片地址。
默认 `REAL_CHAIN_STRICT=true`,Kimi 视觉/话术调用失败会直接报错,便于测试真实链路。
效果图渲染走火山引擎即梦异步接口,默认 `JIMENG_REQ_KEY=jimeng_t2i_v40`;
本地上传图会以 base64 传给即梦,公网图片则直接传 URL。

### 前端 (Taro H5)
```bash
cd frontend
npm install
npm run dev:h5
```
默认 http://127.0.0.1:10086,`/api` 已通过 webpack devServer 代理到后端 8000。

## 部署
- 后端: DigitalOcean App Platform - `aipromo-backend`(Docker,见 `backend/Dockerfile`)
- 前端: DigitalOcean App Platform - `aipromo-frontend`(Static Site,`npm run build:h5` 输出 `dist/`)

环境变量参考 `backend/.env.example` 和 `frontend/.env.production`。
