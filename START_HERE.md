# Start ServeX

## Windows laptop

1. Extract `ServeX_Showcase_MVP_v1.0.0.zip`.
2. Open the extracted `ServeX` folder.
3. Double-click **`start_windows.bat`**. The first start creates a virtual environment and installs dependencies.
4. When the server says it is running, open **http://127.0.0.1:8000**.

Useful screens:

- Customer menu: http://127.0.0.1:8000/
- Table QR studio: http://127.0.0.1:8000/qr
- Restaurant dashboard: http://127.0.0.1:8000/dashboard
- Kitchen display: http://127.0.0.1:8000/kitchen
- API docs: http://127.0.0.1:8000/api/docs

**Demo dashboard key:** `dev-servex-key-change-me`

To stop ServeX, return to the terminal window and press `Ctrl+C`.

Before putting the project on a public server, change `SERVEX_ADMIN_KEY`, set `SERVEX_PUBLIC_BASE_URL` to the actual HTTPS domain and follow the production checklist in `README.md` and `SECURITY.md`.
