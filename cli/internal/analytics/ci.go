package analytics

import "context"

type CIRepository struct {
	Repository string `json:"repository"`
	ID         string `json:"id"`
	ApprovedBy string `json:"approved_by"`
}

func (s *Store) CIRepositories(ctx context.Context) ([]CIRepository, error) {
	rows, err := s.db.QueryContext(ctx, "SELECT repository, github_id, approved_by FROM ci_repositories ORDER BY repository")
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	repos := []CIRepository{}
	for rows.Next() {
		var repo CIRepository
		if err := rows.Scan(&repo.Repository, &repo.ID, &repo.ApprovedBy); err != nil {
			return nil, err
		}
		repos = append(repos, repo)
	}
	return repos, rows.Err()
}

func (s *Store) ApproveCIRepository(ctx context.Context, repo CIRepository) error {
	_, err := s.db.ExecContext(ctx, "INSERT INTO ci_repositories(repository, github_id, approved_by) VALUES (?, ?, ?) ON CONFLICT(repository) DO UPDATE SET github_id=excluded.github_id, approved_by=excluded.approved_by", repo.Repository, repo.ID, repo.ApprovedBy)
	return err
}

func (s *Store) RevokeCIRepository(ctx context.Context, repo string) error {
	_, err := s.db.ExecContext(ctx, "DELETE FROM ci_repositories WHERE repository = ?", repo)
	return err
}

func (s *Store) CIRepositoryID(ctx context.Context, repo string) (string, error) {
	var id string
	err := s.db.QueryRowContext(ctx, "SELECT github_id FROM ci_repositories WHERE repository = ?", repo).Scan(&id)
	return id, err
}
