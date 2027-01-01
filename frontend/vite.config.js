import vue from "@vitejs/plugin-vue"
export default {
  plugins:[vue()],
  define: {
    __VUE_OPTIONS_API__: true,
    __VUE_PROD_DEVTOOLS__: false,
    __VUE_PROD_HYDRATION_MISMATCH_DETAILS__: false
  },
  server: {
    proxy: {
      ...(process.env.DP_JAVA_URL ? {
        '^/api/dp/v1/(health|demo/reviews|product-scopes|versions|versions/[0-9]+/tree|features/dp[0-9]+/regions)([?]|$)':process.env.DP_JAVA_URL
      } : {}),
      '/api/dp/v1':process.env.DP_RULES_URL || 'http://127.0.0.1:18080'
    }
  }
}
