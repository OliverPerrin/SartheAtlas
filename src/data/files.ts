/**
 * The address of a file with the sum of its folder, which vite.config.ts works out at each build.
 * Browsers keep these files for weeks: under the same address, a visitor who comes back would get
 * last month's film or car with today's code.
 */
export const versioned = (url: string, sum: string | undefined) => (sum ? `${url}?v=${sum}` : url);
