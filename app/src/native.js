// Helpers for the Android app (Capacitor). In a browser these fall back to the web APIs.
import { Capacitor } from '@capacitor/core'
import { App } from '@capacitor/app'
import { Geolocation } from '@capacitor/geolocation'

export const isNative = Capacitor.isNativePlatform()

// Android hardware back button: go back a screen, or close the app on the first screen.
export function setupBackButton() {
  if (!isNative) return
  App.addListener('backButton', ({ canGoBack }) => {
    if (canGoBack && window.location.pathname !== '/') window.history.back()
    else App.exitApp()
  })
}

/** Resolve to {lat, lng, accuracy}; reject with {code: 'denied' | 'unavailable', message}. */
export async function getPosition() {
  if (isNative) {
    try {
      let p = await Geolocation.checkPermissions()
      if (p.location !== 'granted') p = await Geolocation.requestPermissions({ permissions: ['location'] })
      if (p.location !== 'granted') throw { code: 'denied' }
      const pos = await Geolocation.getCurrentPosition({ enableHighAccuracy: true, timeout: 20000, maximumAge: 0 })
      return { lat: pos.coords.latitude, lng: pos.coords.longitude, accuracy: pos.coords.accuracy }
    } catch (e) {
      if (e?.code === 'denied' || /denied|permission/i.test(e?.message || '')) throw { code: 'denied' }
      throw { code: 'unavailable', message: /disabled|location services/i.test(e?.message || '')
        ? 'Location is switched off on this phone. Turn on Location in quick settings and try again.'
        : 'Could not get your location. Turn on GPS and try again.' }
    }
  }
  if (!('geolocation' in navigator)) throw { code: 'unavailable', message: 'This phone cannot share its location.' }
  return new Promise((resolve, reject) => navigator.geolocation.getCurrentPosition(
    (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude, accuracy: p.coords.accuracy }),
    (e) => reject(e.code === 1 ? { code: 'denied' } : { code: 'unavailable', message: 'Could not get your location. Turn on GPS and try again.' }),
    { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 }))
}
