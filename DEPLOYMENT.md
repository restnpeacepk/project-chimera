# Frontend Deployment Guide

## ✅ Build Complete

The frontend has been built successfully and is ready for deployment.

**Build Output:** `client/dist/`
**Production API URL:** `https://<your-cloud-run-service-url>`

---

## Deployment Options

### Option 1: Vercel (Recommended)

1. **Login to Vercel CLI:**
   ```bash
   cd client
   vercel login
   ```

2. **Deploy:**
   ```bash
   vercel --prod
   ```

3. **Set Environment Variables (via Vercel Dashboard):**
   - Go to: Settings → Environment Variables
   - Add: `VITE_API_URL` = `https://<your-cloud-run-service-url>`

**Vercel Dashboard:** https://vercel.com/dashboard

---

### Option 2: Firebase Hosting

1. **Install Firebase CLI:**
   ```bash
   npm install -g firebase-tools
   ```

2. **Login:**
   ```bash
   firebase login
   ```

3. **Initialize Hosting:**
   ```bash
   firebase init hosting
   # Select: client/dist as public directory
   # Configure as SPA: Yes
   # Overwrite index.html: No
   ```

4. **Deploy:**
   ```bash
   firebase deploy --only hosting
   ```

---

### Option 3: Netlify

1. **Install Netlify CLI:**
   ```bash
   npm install -g netlify-cli
   ```

2. **Login:**
   ```bash
   netlify login
   ```

3. **Deploy:**
   ```bash
   cd client
   netlify deploy --prod --dir=dist
   ```

4. **Set Environment Variables:**
   - Go to: Site settings → Environment variables
   - Add: `VITE_API_URL` = `https://<your-cloud-run-service-url>`

---

### Option 4: Google Cloud Storage + CDN

1. **Create Storage Bucket:**
   ```bash
   gsutil mb -c STANDARD -l us-central1 gs://chimera-frontend
   ```

2. **Upload Built Files:**
   ```bash
   gsutil -m rsync -r client/dist gs://chimera-frontend
   ```

3. **Make Public:**
   ```bash
   gsutil iam ch allUsers:objectViewer gs://chimera-frontend
   ```

4. **Configure Website:**
   ```bash
   gsutil web set -m index.html -e index.html gs://chimera-frontend
   ```

**Access:** `https://storage.googleapis.com/chimera-frontend/index.html`

---

## Manual Deployment (Any Static Host)

The `client/dist` folder contains a complete static website. You can:

1. **Upload `dist/` contents to any static hosting service:**
   - AWS S3 + CloudFront
   - Azure Static Web Apps
   - GitHub Pages
   - Cloudflare Pages

2. **Ensure SPA routing works:**
   - Configure your host to serve `index.html` for all routes
   - Example (Netlify): Create `_redirects` file:
     ```
     /* /index.html 200
     ```

---

## Testing Locally

Before deploying, test the production build:

```bash
cd client/dist
python -m http.server 8000
```

Visit: `http://localhost:8000`

---

## Post-Deployment

1. **Update CORS in Backend:**
   Add your frontend domain to `main.py`:
   ```python
   app.add_middleware(
       CORSMiddleware,
       allow_origins=["https://your-frontend-domain.vercel.app"],
       ...
   )
   ```

2. **Test End-to-End:**
   - Create a project
   - Upload PDFs
   - Run ingestion
   - View analysis

---

## Current Status

✅ Backend: https://<your-cloud-run-service-url>
⏳ Frontend: Ready to deploy (choose option above)

**Next Step:** Choose a deployment option and follow the steps above.
