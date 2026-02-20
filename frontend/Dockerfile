FROM node:22-alpine AS builder

ARG VITE_API_URL=http://localhost:8000
ARG VITE_API_KEY=test-key-001

WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

FROM node:22-alpine

WORKDIR /app
COPY --from=builder /app/dist ./dist
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package*.json ./
COPY --from=builder /app/server-entry.js ./server-entry.js

EXPOSE 3000
ENV PORT=3000
CMD ["node", "server-entry.js"]
