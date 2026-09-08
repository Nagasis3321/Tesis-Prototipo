FROM node:22.18.0-alpine AS build
# Set the working directory inside the container

WORKDIR /app

ENV PATH=/node_modules/.bin:$PATH

COPY package.json /app/package.json
RUN npm install

COPY . /app
ENV NODE_TLS_REJECT_UNAUTHORIZED=0

RUN npm rebuild esbuild
RUN npm run build:stage
#RUN npm run build 
#--output-path=dist

#--pone tu version del nginx Jorge xd
FROM nginx:1.16.0-alpine

COPY --from=build /app/dist/ /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]