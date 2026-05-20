from slowapi import Limiter
from slowapi.util import get_remote_address

# Limiter compartilhado entre main e as rotas. Mora em módulo próprio
# para evitar import circular (main importa rotas, rotas importam limiter).
limiter = Limiter(key_func=get_remote_address)