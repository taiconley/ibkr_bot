export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-between p-24">
      <div className="z-10 max-w-5xl w-full items-center justify-between font-mono text-sm lg:flex">
        <h1 className="text-4xl font-bold text-center">
          IBKR Trading Platform
        </h1>
      </div>

      <div className="relative flex place-items-center">
        <div className="text-center">
          <h2 className="mb-4 text-2xl font-semibold">
            Welcome to the IBKR Trading Platform
          </h2>
          <p className="text-lg text-gray-600">
            Comprehensive trading platform with strategy development, backtesting, and live trading capabilities
          </p>
          <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-6 border rounded-lg">
              <h3 className="text-xl font-semibold mb-2">Data Services</h3>
              <p className="text-gray-600">Historical and live market data management</p>
            </div>
            <div className="p-6 border rounded-lg">
              <h3 className="text-xl font-semibold mb-2">Strategy Development</h3>
              <p className="text-gray-600">Build and test trading strategies</p>
            </div>
            <div className="p-6 border rounded-lg">
              <h3 className="text-xl font-semibold mb-2">Live Trading</h3>
              <p className="text-gray-600">Deploy strategies for live trading</p>
            </div>
          </div>
        </div>
      </div>
    </main>
  )
}
