package com.settle.common.tenancy;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class OrgTenantResolverTest {

	private final OrgTenantResolver resolver = new OrgTenantResolver();

	@Test
	void onlyTheRootTenantSeesEveryOrg() {
		assertThat(resolver.isRoot(OrgContext.ROOT)).isTrue();
		assertThat(resolver.isRoot(5L)).isFalse();
		assertThat(resolver.isRoot(OrgContext.NONE)).isFalse();
		assertThat(resolver.isRoot(null)).isFalse();
	}

	@Test
	void aSessionKeepsTheOrgItOpenedWith() {
		assertThat(resolver.validateExistingCurrentSessions()).isFalse();
		assertThat(OrgContext.runAs(9L, resolver::resolveCurrentTenantIdentifier)).isEqualTo(9L);
	}
}
