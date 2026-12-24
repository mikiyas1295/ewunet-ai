FROM node:20-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install
COPY . .
ARG EWUNET_API_URL=http://api:8000
ARG NEXT_PUBLIC_CONTACT_EMAIL=
ENV EWUNET_API_URL=$EWUNET_API_URL NEXT_PUBLIC_CONTACT_EMAIL=$NEXT_PUBLIC_CONTACT_EMAIL
RUN npm run build
FROM node:20-alpine
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app ./
USER node
CMD ["npm","start"]
