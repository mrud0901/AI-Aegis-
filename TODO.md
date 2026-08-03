# Climate Disaster System - Render Deployment TODO

## ✅ Phase 1: Project Setup (Completed by BLACKBOXAI)
- [x] Create Procfile
- [x] Update requirements.txt  
- [x] Create runtime.txt
- [x] Add static file serving to app.py
- [x] Setup SQLAlchemy models
- [x] Migrate database.py to SQLAlchemy/Postgres
- [x] Migrate user_database.py to SQLAlchemy/Postgres
- [x] Add Alembic migrations
- [x] Create .env.example

## 🔄 Phase 2: GitHub + Render Deploy (User)
1. Push all files to GitHub repo: `mrud0901/AI-Aegis-` (main branch)
2. Create Render Web Service with form settings above
3. Add Environment Variables in Render dashboard
4. Deploy → Render provisions Postgres DATABASE_URL automatically

## 🔄 Phase 3: Test & Go Live (User + BLACKBOXAI)
1. Test API: `https://ai-aegis-climate-disaster.onrender.com/predict?city=Goa`
2. Test frontend: `https://ai-aegis-climate-disaster.onrender.com/` 
3. Migrate data from local SQLite if needed
4. Verify SMS alerts work

## 📋 Status: Ready for GitHub push & Render deploy

**Next Action**: User - Push to GitHub → Create Render service → Share URL for testing
