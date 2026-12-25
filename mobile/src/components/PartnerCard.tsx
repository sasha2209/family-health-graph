import { useRouter } from 'expo-router';
import { Alert, Image, Linking, Platform, Text, View } from 'react-native';

import { useT } from '../lib/i18n';
import { useSession } from '../lib/session';
import { usePalette } from '../lib/theme';
import { useLoader } from '../lib/useLoader';
import type { PartnerBrand } from '../lib/api';
import { Button, styles } from './ui';

/** The lab or hospital's own band, shown in its colour, with its logo and name (white label). */
export function PartnerBand({ brand, children }: { brand: PartnerBrand; children?: React.ReactNode }) {
  const { t } = useT();
  return (
    <View style={{ backgroundColor: brand.color, borderRadius: 14, padding: 16, gap: 8 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        {brand.logo_url ? (
          <Image source={{ uri: brand.logo_url }} accessibilityIgnoresInvertColors
                 style={{ width: 44, height: 44, borderRadius: 8, backgroundColor: '#fff' }} resizeMode="contain" />
        ) : null}
        <View style={{ flex: 1 }}>
          <Text accessibilityRole="header" style={{ color: '#fff', fontSize: 18, fontWeight: '700' }}>{brand.display_name}</Text>
          {brand.tagline ? <Text style={{ color: '#fff', opacity: 0.9 }}>{brand.tagline}</Text> : null}
        </View>
      </View>
      {children}
      <Text style={{ color: '#fff', opacity: 0.8, fontSize: 12 }}>{t('Powered by Family Health Graph')}</Text>
    </View>
  );
}

/** On Home, for people who joined through a lab or hospital's link: its name, its tests first, a call button. */
export function PartnerCard() {
  const { t } = useT();
  const { api } = useSession();
  const router = useRouter();
  const c = usePalette();
  const { data: brand, reload } = useLoader(() => api.myPartner());
  if (!brand) return null;
  const remove = async () => { await api.leavePartner(); reload(); };
  const confirmRemove = () => {
    const msg = t('Remove {name} from your app? Your record stays as it is, and tests you booked with them are unaffected.',
                  { name: brand.display_name });
    if (Platform.OS === 'web') { if (window.confirm(msg)) void remove(); return; }
    Alert.alert(t('Remove {name}?', { name: brand.display_name }), msg,
                [{ text: t('Cancel'), style: 'cancel' }, { text: t('Remove'), style: 'destructive', onPress: () => void remove() }]);
  };
  return (
    <View style={{ gap: 6 }}>
      <PartnerBand brand={brand}>
        <View style={styles.row}>
          <Button title={t('Your check-ups')} onPress={() => router.push('/schedule')} />
          {brand.support_phone ? (
            <Button title={t('Call {name}', { name: brand.display_name })}
                    onPress={() => Linking.openURL(`tel:${brand.support_phone!.replace(/[^+0-9]/g, '')}`)} />
          ) : null}
        </View>
      </PartnerBand>
      <Text onPress={confirmRemove} accessibilityRole="button"
            style={{ color: c.muted, fontSize: 12, alignSelf: 'flex-end', padding: 4 }}>
        {t('Remove {name} from my app', { name: brand.display_name })}
      </Text>
    </View>
  );
}

export function joinedText(t: (s: string, v?: Record<string, string | number>) => string, brand: PartnerBrand) {
  return t('{name} uses Family Health Graph to keep your family’s reports, family history and check-ups in one place.',
           { name: brand.display_name });
}
