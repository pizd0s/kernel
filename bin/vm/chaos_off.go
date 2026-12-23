//go:build !pizdoschaos

package main

func chaosFail(string) bool {
	return false
}

func setupVmChaos() {
}

type ChaosRulesOf struct{}

func chaosRulesIn(Strings) *ChaosRulesOf {
	return nil
}

func (*ChaosRulesOf) fail(string) bool {
	return false
}

func (*ChaosRulesOf) holds(string) bool {
	return false
}

func (*ChaosRulesOf) given(string) (uint32, bool) {
	return 0, false
}

func compilerEnv() []string {
	return nil
}
