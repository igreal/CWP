FROM node:20-alpine
WORKDIR /app
COPY collab/package.json collab/package-lock.json* ./
RUN npm install --omit=dev
COPY collab/server.js .
USER node
EXPOSE 1234
CMD ["node", "server.js"]
