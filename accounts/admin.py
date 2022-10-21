from django.contrib import admin

from accounts.models import (EntrepriseUserImmo, 
                            EtablissementUserImmo, 
                            UserImmoNoPro, Module)
                    

admin.site.register(EntrepriseUserImmo)
admin.site.register(EtablissementUserImmo)
admin.site.register(UserImmoNoPro)
admin.site.register(Module)




