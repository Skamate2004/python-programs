# Stockroom client

Start the FastAPI server from the `api` directory on port 8000, then start the client:

```sh
cd client
npm install
npm run dev
```

Vite proxies `/products` requests to `http://127.0.0.1:8000`. The product list displays the discounted prices returned by the API. For a production deployment, configure the web server to proxy `/products` to FastAPI as well.

Run `npm run build` and `npm run lint` to check the client.