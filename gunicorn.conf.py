def post_worker_init(worker):
    import threading
    from django.conf import settings
    from labs.trends45 import loop
    if settings.MARKET_AUTO_REFRESH:
        threading.Thread(target=loop,daemon=True,name='daily-market').start()
