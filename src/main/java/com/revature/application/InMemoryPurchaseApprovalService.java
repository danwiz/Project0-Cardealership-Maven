package com.revature.application;

import java.util.Objects;
import com.revature.cardealer.AccountRole;
import com.revature.cardealer.Offer;
import com.revature.cardealer.PurchaseRequest;
import com.revature.cardealer.User;
import com.revature.service.Permission;
import com.revature.service.RoleAuthorizationService;
import com.revature.service.UserAccountRepository;

/** Configured ephemeral purchase boundary. Account monitor precedes Offer monitor. */
final class InMemoryPurchaseApprovalService implements ApplicationPorts.PurchaseApproval {
    private final UserAccountRepository accounts;
    private final RoleAuthorizationService authorization;
    private final Offer offer;
    private final InMemoryCustomerScopeStore scopes;

    InMemoryPurchaseApprovalService(UserAccountRepository accounts, RoleAuthorizationService authorization,
            Offer offer, InMemoryCustomerScopeStore scopes) {
        this.accounts = Objects.requireNonNull(accounts);
        this.authorization = Objects.requireNonNull(authorization);
        this.offer = Objects.requireNonNull(offer);
        this.scopes = Objects.requireNonNull(scopes);
    }

    @Override public int approve(User reviewer, int requestId, int months, boolean rejectOthers) {
        synchronized (accounts) {
            authorization.requireAuthorized(reviewer, Permission.REVIEW_PURCHASE_REQUESTS);
            synchronized (offer) {
                var requests = offer.getPurchaseRequests();
                if (requestId < 0 || requestId >= requests.size()) throw new IllegalArgumentException("unknown request");
                PurchaseRequest request = requests.get(requestId);
                String accountId = request.getCustomerAccountId()
                        .orElseThrow(() -> new SecurityException("purchase request has no verified owner identity"));
                User current = accounts.findByUsername(request.getCustomerName())
                        .filter(u -> u.getRole() == AccountRole.CUSTOMER && accountId.equals(u.getAccountId()))
                        .orElseThrow(() -> new SecurityException("purchase request owner retired or unavailable"));
                String contract = PurchaseRequest.contractIdFor(requestId);
                int price = offer.approveWithOwnership(requestId, months,
                        (car, cost) -> scopes.ownership(current.getUsername()).add(contract, car, cost, months));
                if (rejectOthers) offer.rejectAllOffers();
                return price;
            }
        }
    }
}
