const api = process.env.API_URL || "http://localhost:8000";
export default {
  trailingSlash: true,
  rewrites: async () => [{ source: "/api/:path*/", destination: `${api}/api/:path*/` }],
};
