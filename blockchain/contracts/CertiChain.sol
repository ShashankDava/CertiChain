// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
import "@openzeppelin/contracts/access/AccessControl.sol";

contract CertiChain is AccessControl {
    bytes32 public constant ISSUER_ROLE = keccak256("ISSUER_ROLE");
    struct Certificate {
        bytes32 digest;
        address issuer;
        uint64 issuedAt;
        bool revoked;
    }
    mapping(bytes32 => Certificate) private records;
    event CertificateIssued(bytes32 indexed id, address indexed issuer, bytes32 digest);
    event CertificateRevoked(bytes32 indexed id, address indexed actor);
    constructor(address admin) {
        require(admin != address(0), "Invalid admin");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }
    function authorizeIssuer(address issuer) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(issuer != address(0), "Invalid issuer");
        _grantRole(ISSUER_ROLE, issuer);
    }
    function removeIssuer(address issuer) external onlyRole(DEFAULT_ADMIN_ROLE) {
        _revokeRole(ISSUER_ROLE, issuer);
    }
    function isAuthorizedIssuer(address issuer) public view returns (bool) {
        return hasRole(ISSUER_ROLE, issuer);
    }
    function issueCertificate(bytes32 id, bytes32 digest) external onlyRole(ISSUER_ROLE) {
        require(id != bytes32(0) && digest != bytes32(0), "Invalid record");
        require(records[id].issuer == address(0), "Duplicate certificate");
        records[id] = Certificate(digest, msg.sender, uint64(block.timestamp), false);
        emit CertificateIssued(id, msg.sender, digest);
    }
    function getCertificate(bytes32 id) external view returns (Certificate memory) {
        return records[id];
    }
    // Suspension flags existing records until reinstatement.
    function verifyCertificate(bytes32 id) external view returns (Certificate memory record, bool authorized) {
        record = records[id];
        authorized = isAuthorizedIssuer(record.issuer);
    }
    function revokeCertificate(bytes32 id) external {
        Certificate storage record = records[id];
        require(record.issuer != address(0) && !record.revoked, "Record unavailable");
        require(hasRole(DEFAULT_ADMIN_ROLE, msg.sender) ||
            (msg.sender == record.issuer && isAuthorizedIssuer(msg.sender)), "Unauthorized revocation");
        record.revoked = true;
        emit CertificateRevoked(id, msg.sender);
    }
}