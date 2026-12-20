from django.contrib import admin

from accounts.models import (
                            ConditionUser,
                            EntrepriseUserImmo,
                            EtablissementUserImmo,
                            Module,
                            UserImmoNoPro,
)

admin.site.register(EntrepriseUserImmo)
admin.site.register(EtablissementUserImmo)
admin.site.register(UserImmoNoPro)
admin.site.register(Module)
admin.site.register(ConditionUser)




