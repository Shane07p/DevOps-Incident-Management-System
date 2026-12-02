package com.settle.deploy.repository;

import com.settle.deploy.entity.Deployment;
import com.settle.incident.entity.Incident;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface DeploymentRepository extends JpaRepository<Deployment, Long> {

	@EntityGraph(attributePaths = { "service" })
	Optional<Deployment> findByServiceIdAndVersionAndDeployedAt(Long serviceId, String version, Instant deployedAt);

	@EntityGraph(attributePaths = { "service" })
	List<Deployment> findAllByServiceIdOrderByDeployedAtDescIdDesc(Long serviceId);

	/** How long before an incident its service's deploys count as suspects (FR-20.1). */
	Duration SUSPECT_WINDOW = Duration.ofHours(2);

	/**
	 * The deploys an incident shows, newest first: every deploy linked to it, however old (#152), and its service's
	 * deploys in the two hours up to its creation, ends included. A deploy that is both appears once.
	 */
	default List<Deployment> findForIncident(Incident incident) {
		Instant createdAt = incident.getCreatedAt();
		return findLinkedOrInWindow(incident.getId(), incident.getService().getId(), createdAt.minus(SUSPECT_WINDOW), createdAt);
	}

	@EntityGraph(attributePaths = { "service" })
	@Query("""
			select d from Deployment d
			where d.id in (select link.deployment.id from IncidentDeployment link where link.incident.id = :incidentId)
			   or (d.service.id = :serviceId and d.deployedAt >= :from and d.deployedAt <= :to)
			order by d.deployedAt desc, d.id desc
			""")
	List<Deployment> findLinkedOrInWindow(
			@Param("incidentId") Long incidentId,
			@Param("serviceId") Long serviceId,
			@Param("from") Instant from,
			@Param("to") Instant to
	);
}
