/* SPDX-License-Identifier: MIT. Equivalent bounded profile validation. */
static int ha_validate(const ha_profile *p,unsigned quick) {
 for(unsigned i=0;i<30;i++){
  const ha_binding *b=&p->button[i];unsigned k=b->kind,v=b->value,m=b->modifiers;
  if(b->reserved || k>(quick?HA_INHERIT:HA_OFF))return 0;
  if(k==HA_KEY){
   if(v==0){if(!m)return 0;}
   else if(v-4u>0xa0u && v-0xe0u>7u)return 0;
  }else if(m || (k==HA_PAD ? v>=30 : k==HA_MOUSE ? v-1u>=5u : v!=0))return 0;
 }
 for(unsigned i=0;i<2;i++){
  const ha_stick *s=&p->stick[i];unsigned mode=s->mode,source=s->activation&127;
  if(quick && mode==3){if(s->speed|s->deadzone|s->activation)return 0;continue;}
  if(mode>4 || mode==3 || !s->speed || s->deadzone>90)return 0;
  if(mode==2){if(quick || source-1u>=22u)return 0;}else if(s->activation)return 0;
 }
 return 1;
}
