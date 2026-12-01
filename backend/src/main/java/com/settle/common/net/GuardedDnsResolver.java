package com.settle.common.net;

import java.net.InetAddress;
import java.net.UnknownHostException;
import org.apache.hc.client5.http.DnsResolver;
import org.apache.hc.client5.http.SystemDefaultDnsResolver;

/**
 * Resolves a host and refuses it when any of its addresses is internal (see {@link InternalAddresses}). An HTTP
 * client built with this resolver connects only to the addresses it checked, so a name that resolves somewhere
 * public when a URL is saved and to 127.0.0.1 a second later is refused on the second lookup too (DNS
 * rebinding). Used by every request the backend sends to an address someone typed in: uptime monitors and an
 * org's Grafana.
 */
public final class GuardedDnsResolver implements DnsResolver {

	private final DnsResolver delegate;

	private final boolean allowPrivateTargets;

	/** {@code allowPrivateTargets} turns the address check off, for local runs against {@code localhost}. */
	public GuardedDnsResolver(boolean allowPrivateTargets) {
		this(SystemDefaultDnsResolver.INSTANCE, allowPrivateTargets);
	}

	public GuardedDnsResolver(DnsResolver delegate, boolean allowPrivateTargets) {
		this.delegate = delegate;
		this.allowPrivateTargets = allowPrivateTargets;
	}

	public boolean allowsPrivateTargets() {
		return allowPrivateTargets;
	}

	@Override
	public InetAddress[] resolve(String host) throws UnknownHostException {
		return allowPrivateTargets ? delegate.resolve(host) : publicAddresses(host);
	}

	@Override
	public String resolveCanonicalHostname(String host) throws UnknownHostException {
		return delegate.resolveCanonicalHostname(host);
	}

	/** Every address of {@code host}, or an {@link UnknownHostException} whose message says why it is refused. */
	public InetAddress[] publicAddresses(String host) throws UnknownHostException {
		InetAddress[] addresses;
		try {
			addresses = delegate.resolve(host);
		}
		catch (UnknownHostException e) {
			throw new UnknownHostException("The host " + host + " could not be found");
		}
		for (InetAddress address : addresses) {
			if (InternalAddresses.isInternal(address)) {
				throw new UnknownHostException("The URL must not point to a private or local network address");
			}
		}
		return addresses;
	}
}
