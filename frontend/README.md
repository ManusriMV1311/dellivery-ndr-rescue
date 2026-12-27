# Dellivery NDR Rescue — Frontend

React and TypeScript operations dashboard for the Dellivery NDR Rescue prototype.

## Technology

- React
- TypeScript
- Vite
- Lucide React
- Recharts dependency

## Requirements

- Node.js
- npm

## Installation

From this directory:

```powershell
npm install
```

## Development

```powershell
npm run dev
```

Open the local address displayed by Vite.

## Production build

```powershell
npm run build
```

This runs the TypeScript build followed by the Vite production build.

## Lint

```powershell
npm run lint
```

## Preview production build

```powershell
npm run preview
```

## Main interface areas

The dashboard includes operational overview, NDR queue, recovery center, shipment views, analytics and settings/help navigation.

The Recovery Center provides session selection, conversation history, workflow status and customer-response interaction within the prototype.

## Integration note

The customer conversation interface is simulated. It should not be described as a deployed WhatsApp or other live customer messaging integration.

The dashboard's available metrics depend on the backend API data currently exposed. Historical performance metrics should not be inferred from current-page or in-memory data.

See the root README and the documentation in `../docs/` for backend setup, architecture and limitations.
