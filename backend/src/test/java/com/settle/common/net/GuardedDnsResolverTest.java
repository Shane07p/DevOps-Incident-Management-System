package com.settle.common.net;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Map;
import org.apache.hc.client5.http.DnsResolver;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class GuardedDnsResolverTest {

	private static final InetAddress PUBLIC = address(8, 8, 8, 8);

	private static final InetAddress METADATA = address(169, 254, 169, 254);

	/** A fixed table instead of real DNS, so every test sees the same answers. */
	private static final DnsResolver TABLE = new DnsResolver() {
		private final Map<String, InetAddress[]> hosts = Map.of(
				"public.test", new InetAddress[] {PUBLIC},
				"mixed.test", new InetAddress[] {PUBLIC, METADATA});

		@Override
		public InetAddress[] resolve(String host) throws UnknownHostException {
			InetAddress[] found = hosts.get(host);
			if (found == null) {
				throw new UnknownHostException(host);
			}
			return found;
		}

		@Override
		public String resolveCanonicalHostname(String host) {
			return "canonical." + host;
		}
	};

	@Test
	@DisplayName("A host whose addresses are all public resolves to them")
	void publicHostResolves() throws UnknownHostException {
		assertThat(new GuardedDnsResolver(TABLE, false).resolve("public.test")).containsExactly(PUBLIC);
	}

	@Test
	@DisplayName("One internal address among public ones is enough to refuse the host")
	void anyInternalAddressRefuses() {
		assertThatThrownBy(() -> new GuardedDnsResolver(TABLE, false).resolve("mixed.test"))
				.isInstanceOf(UnknownHostException.class)
				.hasMessage("The URL must not point to a private or local network address");
	}

	@Test
	@DisplayName("An unknown host says which name could not be found")
	void unknownHostIsNamed() {
		assertThatThrownBy(() -> new GuardedDnsResolver(TABLE, false).resolve("missing.test"))
				.isInstanceOf(UnknownHostException.class)
				.hasMessage("The host missing.test could not be found");
	}

	@Test
	@DisplayName("With private targets allowed (local runs), internal addresses pass through unchecked")
	void privateTargetsAllowed() throws UnknownHostException {
		GuardedDnsResolver resolver = new GuardedDnsResolver(TABLE, true);

		assertThat(resolver.allowsPrivateTargets()).isTrue();
		assertThat(resolver.resolve("mixed.test")).containsExactly(PUBLIC, METADATA);
	}

	@Test
	@DisplayName("The canonical name comes from the underlying resolver")
	void canonicalNameIsDelegated() throws UnknownHostException {
		assertThat(new GuardedDnsResolver(TABLE, false).resolveCanonicalHostname("public.test")).isEqualTo("canonical.public.test");
	}

	private static InetAddress address(int a, int b, int c, int d) {
		try {
			return InetAddress.getByAddress(new byte[] {(byte) a, (byte) b, (byte) c, (byte) d});
		}
		catch (UnknownHostException e) {
			throw new IllegalStateException(e);
		}
	}
}
