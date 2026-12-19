/**
 * Auth routes share the same backend error translation as every other route
 * handler. The implementation lives in `lib/api-response.ts`.
 */
export { backendErrorResponse as authErrorResponse } from "@/lib/api-response";
