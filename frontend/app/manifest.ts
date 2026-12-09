import type { MetadataRoute } from 'next'


export default function manifest(): MetadataRoute.Manifest {
    return {
      name: 'Milify',
      short_name: 'Milify',
      description: 'Milify music',
      start_url: '/auth/login',
      display: 'standalone',
      background_color: '#ffffff',
      theme_color: '#000000',
      icons: [
        {
          src: "/Icons/milify-192.png",
          sizes: '192x192',
          type: 'image/png',
        },
        {
          src: "/Icons/milify-512.png",
          sizes: '512x512',
          type: 'image/png',
        },
      ],
    }
  }