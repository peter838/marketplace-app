# Marketplace APP Frontend

React + Vite frontend for the Marketplace App platform.

## Installation

```bash
cd frontend
npm install
```

## Development

```bash
npm run dev
```

The app will be available at http://localhost:5173

## Build

```bash
npm run build
```

## Testing

```bash
npm test
```

## API Configuration

The frontend is configured to proxy API requests to the backend running on port 8000.

- Set `VITE_API_URL` in `.env` to customize the API endpoint
- Default: `http://localhost:8000`

## Project Structure

```
frontend/
├── public/
├── src/
│   ├── components/
│   │   ├── InstallContext.tsx
│   │   ├── InstallButton.tsx
│   │   ├── FeedbackWidget.tsx
│   │   └── InlineFeedback.tsx
│   ├── pages/
│   │   ├── AppDetailPage.tsx
│   │   └── Marketplace.tsx
│   ├── types.ts
│   ├── utils/
│   │   ├── api.ts
│   │   └── helpers.ts
│   ├── App.jsx
│   └── main.jsx
├── index.html
├── vite.config.js
└── tailwind.config.js
```

## Testing Install Flow

1. Start backend: `cd backend && python -m uvicorn app.main:app --reload`
2. Start frontend: `cd frontend && npm run dev`
3. Navigate to http://localhost:5173/apps/invoice-app
4. Click "Install" button
5. Verify install status changes to "Uninstall"
