# Nullable Field Implementation Checklist

Use when implementing a new optional/nullable field across a full-stack application. This is the follow-up to planning — the actual implementation sequence.

## Backend Layer (in order)

### 1. Database Schema

**Location:** `backend/db/init.sql`

Add the column to the table definition:
```sql
cloudfront_domain VARCHAR(255) NULL
```

**For existing databases**, create a migration file:

**Location:** `backend/db/migrations/add_<field>_to_<table>.sql`
```sql
ALTER TABLE Server ADD COLUMN cloudfront_domain VARCHAR(255) NULL AFTER ip_server;
```

### 2. Backend Routes - Create Endpoint

**Location:** `backend/routes/<entity>.js`

Update POST handler to accept and store the new field:

```javascript
// Destructure from req.body
const { domain, auth, nama_server, cloudfront_domain, ... } = req.body;

// Update INSERT query
const [result] = await connection.query(
  `INSERT INTO Server (domain, auth, ..., cloudfront_domain) VALUES (?, ?, ..., ?)`,
  [domain, auth, ..., cloudfront_domain || null]
);
```

### 3. Backend Routes - Update Endpoint

Same file, update PUT/PATCH handler:

```javascript
// Destructure
const { domain, auth, ..., cloudfront_domain, ... } = req.body;

// Update UPDATE query
await connection.query(
  `UPDATE Server SET domain = ?, ..., cloudfront_domain = ? WHERE id = ?`,
  [domain, ..., cloudfront_domain || null, req.params.id]
);
```

### 4. Backend Routes - Response Endpoints

Any endpoint that returns the entity should include the new field:

**Create account endpoint:**
```javascript
res.json({
  success: true,
  data: { 
    ...responseData, 
    cloudfront_domain: server.cloudfront_domain || null,
    ...otherFields 
  }
});
```

**Get user accounts endpoint (with JOIN):**
```javascript
// In SELECT query
SELECT va.*, s.domain as server_domain, s.cloudfront_domain as cloudfront_domain
FROM vpn_account va
LEFT JOIN Server s ON va.server_id = s.id

// In response mapping
return {
  ...accountFields,
  cloudfront_domain: row.cloudfront_domain
};
```

**Trial endpoint:**
```javascript
// For ZiVPN-specific branch
accountData = {
  ...existingFields,
  cloudfront_domain: server.cloudfront_domain || null
};

// For standard protocols
accountData = transformData(apiResponse.data, protocol);
accountData.cloudfront_domain = server.cloudfront_domain || null;
```

## Frontend Layer (in order)

### 5. TypeScript Types

**Location:** `src/types/<entity>.ts`

Add to all relevant interfaces:

```typescript
export interface Server {
  id: number;
  domain: string;
  // ...existing fields
  cloudfront_domain?: string;  // Add as optional
}

export interface AccountData {
  // ...existing fields
  cloudfront_domain?: string;  // Add to response types too
}

export interface UserVPNAccount {
  // ...existing fields
  cloudfront_domain?: string;  // Add to user-facing types
}
```

### 6. Service Layer Types

**Location:** `src/services/<entity>Service.ts`

Update request/response interfaces:

```typescript
interface ServerData {
  // ...existing
  cloudfront_domain?: string;
}

interface AddServerRequest {
  // ...existing
  cloudfront_domain?: string;
}

interface UpdateServerRequest {
  // ...existing
  cloudfront_domain?: string;
}
```

### 7. Admin Dashboard - Form Types & Defaults

**Location:** `src/pages/<Entity>Dashboard.tsx`

Update form interfaces:
```typescript
interface AddServerForm {
  // ...existing
  cloudfront_domain?: string;
}

interface EditServerForm {
  // ...existing
  cloudfront_domain?: string;
}
```

Update default values in `useForm`:
```typescript
const form = useForm<AddServerForm>({
  defaultValues: {
    // ...existing
    cloudfront_domain: '',
  }
});

const editForm = useForm<EditServerForm>({
  defaultValues: {
    // ...existing
    cloudfront_domain: '',
  }
});
```

Update `editForm.reset()` in the edit handler:
```typescript
const handleEditServer = (server: ServerData) => {
  editForm.reset({
    // ...existing
    cloudfront_domain: server.cloudfront_domain || '',
  });
};
```

### 8. Admin Dashboard - Form Inputs

Add input field to BOTH add and edit forms:

**Add form:**
```tsx
<FormField
  control={form.control}
  name="cloudfront_domain"
  render={({ field }) => (
    <FormItem>
      <FormLabel>Domain Cloudfront (Opsional)</FormLabel>
      <FormControl>
        <Input placeholder="d3p6f64dg89n17.cloudfront.net:443" {...field} />
      </FormControl>
      <FormMessage />
    </FormItem>
  )}
/>
```

**Edit form:** (same structure, but use `editForm.control`)

### 9. User-Facing Components - Display

**Location:** `src/components/<Entity>Result.tsx` and `<Entity>DetailModal.tsx`

**Conditional rendering pattern:**
```tsx
{accountData.cloudfront_domain && (
  <div className="flex justify-between items-center">
    <span>Cloudfront:</span>
    <div className="flex items-center space-x-2">
      <code className="bg-background px-2 py-1 rounded">
        {accountData.cloudfront_domain}
      </code>
      <Button
        size="sm"
        variant="ghost"
        onClick={() => copyToClipboard(accountData.cloudfront_domain!, 'Cloudfront')}
      >
        <Copy className="h-3 w-3" />
      </Button>
    </div>
  </div>
)}
```

**Match existing spacing patterns:**
- Use same flex layout as adjacent fields
- `justify-between items-center` for label-value pairs
- `space-x-2` between value and button
- Consistent gap classes from parent container

### 10. Export/Download TXT

Add to text export function:

```typescript
const generateConfigText = () => {
  let content = '';
  content += `Username: ${accountData.username}\n`;
  content += `Domain: ${accountData.domain}\n`;
  
  // Add conditionally
  if (accountData.cloudfront_domain) {
    content += `Cloudfront: ${accountData.cloudfront_domain}\n`;
  }
  
  // ...rest of fields
  return content;
};
```

## Verification Checklist

Before marking complete:

- [ ] DB schema updated (init.sql + migration file)
- [ ] POST endpoint accepts new field
- [ ] PUT endpoint accepts new field
- [ ] All response endpoints return new field
- [ ] TypeScript types updated (entity, account, user types)
- [ ] Service layer interfaces updated
- [ ] Form interfaces updated
- [ ] Form default values include new field
- [ ] Add form has input field
- [ ] Edit form has input field
- [ ] editForm.reset() includes new field
- [ ] User-facing display components show field conditionally
- [ ] Copy button implemented (if applicable)
- [ ] TXT export includes field conditionally
- [ ] `npm run build` succeeds with no TypeScript errors

## Common Pitfalls

- **Forgetting to update `editForm.reset()`** — the edit form will show empty values even when data exists. Always update the reset call to include the new field.
- **Adding to types but not to form defaults** — form will have `undefined` instead of empty string, causing controlled/uncontrolled input warnings.
- **Missing the field in JOIN queries** — when the field lives in a related table, the SELECT must explicitly include it or it won't appear in the response.
- **Conditional rendering without null check** — use `{field && (...)}` pattern to hide when empty; don't render empty rows.
- **Inconsistent spacing** — copy the exact flex classes from adjacent fields to maintain visual alignment.
- **Forgetting trial endpoints** — trial accounts often use separate routes; ensure they also include the new field.

## Format-Specific Notes

### MySQL
- `VARCHAR(255) NULL` for optional string fields
- Use `field || null` in queries to convert empty string to NULL

### TypeScript
- Optional property: `field?: string`
- Null check in conditional: `field && ...`
- Non-null assertion when you know it's safe: `field!`

### React Hook Form
- Optional fields should have empty string default: `field: ''`
- Use `|| ''` when populating from potentially null data

## Related Patterns

For more on the planning/discussion phase before implementation, see the main SKILL.md.
