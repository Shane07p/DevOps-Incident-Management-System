package com.settle.auth.repository;

import com.settle.auth.entity.OAuthProvider;
import com.settle.auth.entity.UserIdentity;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface UserIdentityRepository extends JpaRepository<UserIdentity, Long> {

	Optional<UserIdentity> findByProviderAndSubject(OAuthProvider provider, String subject);

	/** The providers linked to a person, oldest link first. */
	@Query("select i.provider from UserIdentity i where i.user.id = :userId order by i.createdAt, i.id")
	List<OAuthProvider> findProvidersOf(@Param("userId") long userId);
}
