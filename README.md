🚀 Insighta Labs – Intelligence Query Engine (Stage 3)
A production-ready backend system that transforms raw demographic data into a powerful, queryable intelligence API. Built with Flask, SQLite, and integrated external APIs.

📌 Overview
This project extends a basic profile data collector into a fully functional backend service with:


Authentication (GitHub OAuth + JWT)


Role-based access control (Admin / Analyst)


Filtering, sorting, and pagination


Natural language query parsing


Rate limiting


CSV export


Production deployment (uWSGI)



🏗️ Architecture


Backend Framework: Flask


Database: SQLite


Authentication: GitHub OAuth + JWT


Rate Limiting: Flask-Limiter


Deployment: PythonAnywhere (uWSGI)



⚙️ Features
🔐 Authentication & Authorization


GitHub OAuth login (PKCE flow)


JWT-based access & refresh tokens


Role-based access:


Admin: Full access


Analyst: Read-only access





📊 Profile Intelligence Engine
Profiles are enriched using:


Gender → genderize.io


Age → agify.io


Nationality → nationalize.io



🔎 Query Capabilities
Structured Filtering

Sorting

Pagination


🧠 Natural Language Search


📤 CSV Export (Admin Only)


🗑️ Delete Profile (Admin Only)


⚡ Rate Limiting


Default: 100 requests/minute


Profiles endpoint: 20 requests/minute



📁 Project Structure


🔑 Environment Variables
Set these in your WSGI file (PythonAnywhere):


🔐 Authentication Flow


User visits:





Redirect to GitHub OAuth


GitHub redirects back:





Backend:




Exchanges code for access token


Fetches GitHub user


Generates JWT tokens



🧪 API Endpoints
MethodEndpointDescriptionAuthGET/Health check❌GET/auth/githubStart OAuth❌GET/auth/callbackOAuth callback❌POST/auth/refreshRefresh token❌POST/api/v1/profilesCreate profile✅ AdminGET/api/v1/profilesGet profiles✅GET/api/v1/profiles/searchNL search✅GET/api/v1/profiles/exportExport CSV✅ AdminDELETE/api/v1/profiles/<id>Delete profile✅ Admin

🧰 Installation (Local)


🌐 Deployment (PythonAnywhere)


Upload project to:





Configure WSGI:





Reload web app



⚠️ Known Limitations


SQLite not ideal for high concurrency


In-memory rate limiting (not production-grade)


PKCE verifier stored in-memory (can break across workers)



🚀 Future Improvements


Redis for rate limiting


PostgreSQL migration


Persistent OAuth state storage


Frontend dashboard


Advanced analytics


